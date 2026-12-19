"""知识库：PostgreSQL + pgvector + FastEmbed。

只有配置了 VECTOR_DATABASE_URL 才启用；失败时返回明确状态，不影响聊天主流程。
"""

from __future__ import annotations

import asyncio
from typing import Any

from app.config.setting import settings
from app.core.logger import logger

from .pgvector_hybrid import ChineseHybridPgVector, ChineseLexicalReranker

_knowledge: Any | None = None
_lock = asyncio.Lock()


async def get_knowledge() -> Any:
    """懒加载 Agno Knowledge + PgVector + FastEmbed。"""
    global _knowledge
    if not settings.VECTOR_DATABASE_URL:
        raise RuntimeError("未配置 VECTOR_DATABASE_URL，知识库未启用")
    if _knowledge is not None:
        return _knowledge
    async with _lock:
        if _knowledge is not None:
            return _knowledge
        from agno.knowledge.embedder.fastembed import FastEmbedEmbedder
        from agno.knowledge.knowledge import Knowledge
        from agno.vectordb.search import SearchType

        embedder = FastEmbedEmbedder(
            id=settings.FASTEMBED_MODEL,
            dimensions=settings.FASTEMBED_DIMENSIONS,
        )
        vector_db = ChineseHybridPgVector(
            table_name=settings.VECTOR_TABLE_NAME,
            db_url=settings.VECTOR_DATABASE_URL,
            embedder=embedder,
            create_schema=True,
            search_type=SearchType.hybrid,
            vector_score_weight=0.6,
            reranker=ChineseLexicalReranker(),
        )
        await vector_db.async_create()
        # 模型下载失败时 Agno 仍可能写入 embedding=NULL 的文档，后续向量检索会
        # 因 distance=NULL 报错；初始化时清理这类不可检索的脏行。
        try:
            from sqlalchemy import text

            with vector_db.db_engine.begin() as conn:
                conn.execute(
                    text(
                        f"DELETE FROM {vector_db.schema}.{vector_db.table_name} "
                        "WHERE embedding IS NULL"
                    )
                )
                # 兼容权限上线前写入的文档：默认公开。
                conn.execute(
                    text(
                        f"UPDATE {vector_db.schema}.{vector_db.table_name} "
                        "SET meta_data = coalesce(meta_data, '{}'::jsonb) || "
                        "'{\"visibility\":\"public\"}'::jsonb "
                        "WHERE meta_data->>'visibility' IS NULL"
                    )
                )
        except Exception as exc:
            logger.warning("知识库脏行清理失败: {}", exc)
        _knowledge = Knowledge(
            name="fastapiadmin_knowledge",
            description="FastapiAdmin 操作手册与故障处理知识库",
            vector_db=vector_db,
            max_results=5,
        )
        logger.info("知识库已初始化: table={} model={}", settings.VECTOR_TABLE_NAME, settings.FASTEMBED_MODEL)
        return _knowledge


async def ingest_text(
    title: str,
    content: str,
    source: str = "manual",
    visibility: str = "public",
    role_ids: list[int] | None = None,
) -> dict[str, Any]:
    knowledge = await get_knowledge()
    await knowledge.ainsert(
        name=title,
        text_content=content,
        metadata={
            "source": source,
            "title": title,
            "visibility": visibility,
            "role_ids": role_ids or [],
        },
    )
    return {"title": title, "source": source, "status": "indexed"}


async def _user_role_ids(auth: Any) -> set[int]:
    """当前用户有效的角色 ID：停用/已删除的角色不再授予文档可见性。"""
    from sqlalchemy import text

    from app.core.database import async_db_session

    async with async_db_session() as db:
        rows = (
            await db.execute(
                text(
                    "SELECT ur.role_id FROM sys_user_roles ur "
                    "JOIN sys_role r ON r.id = ur.role_id "
                    "WHERE ur.user_id = :uid AND r.status = 0 AND r.is_deleted = false"
                ),
                {"uid": auth.user.id},
            )
        ).all()
        return {int(row[0]) for row in rows}


def _doc_visible(doc: Any, role_ids: set[int]) -> bool:
    meta = doc.meta_data or {}
    visibility = meta.get("visibility", "public")
    if visibility == "public":
        return True
    if visibility == "admin":
        return False
    if visibility == "roles":
        return bool(role_ids & {int(x) for x in (meta.get("role_ids") or [])})
    return False


async def search_knowledge(
    query: str, limit: int = 5, auth: Any | None = None
) -> dict[str, Any]:
    """按文档可见性过滤后的知识库检索。

    auth 必传：缺失时直接报错（fail-closed），不再返回未过滤的全量文档。
    """
    if auth is None or getattr(auth, "user", None) is None:
        from app.core.exceptions import CustomException

        raise CustomException(msg="知识库检索缺少鉴权上下文")
    knowledge = await get_knowledge()
    count = max(1, min(int(limit or 5), 10))
    is_superuser = bool(getattr(auth.user, "is_superuser", False))
    # 角色过滤包含数组交集，不能只靠 pgvector 的 JSONB contains；先多取候选，
    # 再按 public / role_ids 精确过滤。
    fetch_count = count if is_superuser else min(count * 4, 40)
    # Agno 的 asearch 在部分 PgVector/线程组合下会丢失 distance；这里显式走同步 search 的线程池。
    docs = await asyncio.to_thread(knowledge.search, query, max_results=fetch_count)
    if not is_superuser:
        role_ids = await _user_role_ids(auth)
        docs = [doc for doc in docs if _doc_visible(doc, role_ids)][:count]
    return {
        "query": query,
        "total": len(docs),
        "items": [
            {
                "title": doc.name or "",
                "content": str(doc.content or "")[:800],
                "source": (doc.meta_data or {}).get("source", "manual") if doc.meta_data else "manual",
            }
            for doc in docs
        ],
    }


async def list_documents(limit: int = 100) -> dict[str, Any]:
    """列出知识库文档（按名称聚合 chunk），用于管理界面。"""
    from sqlalchemy import func, select

    knowledge = await get_knowledge()
    vector_db = knowledge.vector_db
    table = vector_db.table
    count = max(1, min(int(limit or 100), 200))
    with vector_db.Session() as session:
        rows = session.execute(
            select(
                table.c.name,
                table.c.meta_data,
                func.count().label("chunks"),
                func.max(table.c.created_at).label("updated_at"),
            )
            .group_by(table.c.name, table.c.meta_data)
            .order_by(func.max(table.c.created_at).desc())
            .limit(count)
        ).all()
    items = []
    for row in rows:
        meta = row.meta_data or {}
        items.append(
            {
                "name": row.name or "",
                "source": meta.get("source", "manual"),
                "visibility": meta.get("visibility", "public"),
                "role_ids": meta.get("role_ids") or [],
                "chunks": int(row.chunks),
                "updated_at": row.updated_at.isoformat() if row.updated_at else None,
            }
        )
    return {"total": len(items), "items": items}


async def delete_document(name: str) -> dict[str, Any]:
    knowledge = await get_knowledge()
    ok = await asyncio.to_thread(knowledge.vector_db.delete_by_name, name)
    return {"name": name, "deleted": bool(ok)}


async def ingest_file(
    filename: str,
    content: bytes,
    source: str = "upload",
    visibility: str = "public",
    role_ids: list[int] | None = None,
) -> dict[str, Any]:
    """通过 Agno reader 解析 PDF/Word/TXT/Markdown 并写入知识库。"""
    import tempfile
    from pathlib import Path

    suffix = Path(filename).suffix.lower()
    if suffix not in {".pdf", ".docx", ".txt", ".md", ".markdown"}:
        raise ValueError("仅支持 PDF、DOCX、TXT、Markdown 文件")
    knowledge = await get_knowledge()
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(content)
        temp_path = tmp.name
    try:
        await knowledge.ainsert(
            name=filename,
            path=temp_path,
            metadata={
                "source": source,
                "title": filename,
                "original_name": filename,
                "visibility": visibility,
                "role_ids": role_ids or [],
            },
        )
    finally:
        Path(temp_path).unlink(missing_ok=True)
    return {"title": filename, "source": source, "status": "indexed"}


async def ask_knowledge(
    auth: Any, redis: Any, query: str, limit: int = 5
) -> dict[str, Any]:
    """知识库问答：先检索，再把 citations 作为结构化结果返回。"""
    from app.modules.task.ai.chat.crud import TEAM_ID, _get_agno_db
    from app.modules.task.ai.chat.service import get_user_model_config
    from app.utils.ai_factory import AgnoFactory

    found = await search_knowledge(query, limit, auth)
    items = found.get("items") or []
    citations = [
        {"title": item["title"], "source": item["source"]}
        for item in items
        if item.get("title")
    ]
    # 去重，保持命中顺序
    seen: set[tuple[str, str]] = set()
    citations = [
        item for item in citations if not (tuple(item.values()) in seen or seen.add(tuple(item.values())))
    ]
    if not items:
        return {"answer": "知识库中没有找到相关内容。", "citations": []}

    context = "\n\n".join(
        f"【{item['title']}】\n{item['content']}" for item in items
    )
    prompt = (
        "你是一个知识库问答助手。只根据下面的资料回答，不要编造。"
        "回答末尾列出引用文档标题，格式为「参考：标题1、标题2」。\n\n"
        f"资料：\n{context}\n\n问题：{query}"
    )
    model_config = await get_user_model_config(redis, auth.user.id) if redis is not None else None
    team = AgnoFactory().create_agent(
        user_id=auth.user.username or "user",
        team_id=TEAM_ID,
        session_id=f"knowledge-ask-{__import__('uuid').uuid4().hex}",
        model_config=model_config,
        tools=[],
        db=_get_agno_db(),
        enable_memory=False,
        enable_session_summary=False,
    )
    result = await team.arun(input=prompt)
    answer = str(getattr(result, "content", None) or "")
    # 只保留回答中实际提到的文档，避免把全部召回文档都标成“引用”
    cited = [item for item in citations if item["title"] in answer]
    return {"answer": answer, "citations": cited or citations}


async def get_document(name: str) -> dict[str, Any]:
    """读取文档详情，合并分片内容供编辑。"""
    from sqlalchemy import select

    knowledge = await get_knowledge()
    table = knowledge.vector_db.table
    with knowledge.vector_db.Session() as session:
        rows = session.execute(
            select(table.c.content, table.c.meta_data, table.c.created_at)
            .where(table.c.name == name)
            .order_by(table.c.created_at.asc())
        ).all()
    if not rows:
        raise ValueError("知识文档不存在")
    meta = rows[0].meta_data or {}
    content = "\n".join(str(row.content) for row in rows if row.content)
    return {
        "name": name,
        "content": content,
        "source": meta.get("source", "manual"),
        "visibility": meta.get("visibility", "public"),
        "role_ids": meta.get("role_ids") or [],
    }


async def update_document(
    old_name: str,
    title: str,
    content: str,
    source: str = "manual",
    visibility: str = "public",
    role_ids: list[int] | None = None,
) -> dict[str, Any]:
    """更新文档：删除旧分片后重新写入，标题变化也会同步。"""
    await get_document(old_name)
    await delete_document(old_name)
    result = await ingest_text(title, content, source, visibility, role_ids)
    result["old_name"] = old_name
    return result


async def reindex_document(name: str) -> dict[str, Any]:
    """按现有内容重新解析、切片和向量化。"""
    detail = await get_document(name)
    await delete_document(name)
    result = await ingest_text(
        detail["name"],
        detail["content"],
        detail["source"],
        detail["visibility"],
        detail["role_ids"],
    )
    result["reindexed"] = True
    return result


async def evaluate_retrieval(
    auth: Any, cases: list[dict[str, str]], top_k: int = 5
) -> dict[str, Any]:
    """按问题/期望标题评测检索命中率与 MRR，不调用 LLM。"""
    k = max(1, min(int(top_k or 5), 10))
    evaluated: list[dict[str, Any]] = []
    reciprocal_ranks: list[float] = []
    for case in cases:
        query = str(case.get("query") or "").strip()
        expected = str(case.get("expected_title") or "").strip()
        if not query or not expected:
            continue
        result = await search_knowledge(query, k, auth)
        titles = [item["title"] for item in result["items"]]
        rank = next((index + 1 for index, title in enumerate(titles) if title == expected), 0)
        hit = rank > 0
        evaluated.append(
            {
                "query": query,
                "expected_title": expected,
                "hit": hit,
                "rank": rank or None,
                "titles": titles,
            }
        )
        reciprocal_ranks.append(1.0 / rank if rank else 0.0)
    total = len(evaluated)
    return {
        "total": total,
        "top_k": k,
        "hit_rate": round(sum(item["hit"] for item in evaluated) / total, 4) if total else 0.0,
        "mrr": round(sum(reciprocal_ranks) / total, 4) if total else 0.0,
        "items": evaluated,
    }
