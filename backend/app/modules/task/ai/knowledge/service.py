"""知识库：PostgreSQL + pgvector + FastEmbed。

只有配置了 VECTOR_DATABASE_URL 才启用；失败时返回明确状态，不影响聊天主流程。
"""

from __future__ import annotations

import asyncio
from typing import Any

from app.config.setting import settings
from app.core.logger import logger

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
        from agno.vectordb.pgvector import PgVector

        embedder = FastEmbedEmbedder(
            id=settings.FASTEMBED_MODEL,
            dimensions=settings.FASTEMBED_DIMENSIONS,
        )
        vector_db = PgVector(
            table_name=settings.VECTOR_TABLE_NAME,
            db_url=settings.VECTOR_DATABASE_URL,
            embedder=embedder,
            create_schema=True,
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


async def ingest_text(title: str, content: str, source: str = "manual") -> dict[str, Any]:
    knowledge = await get_knowledge()
    await knowledge.ainsert(
        name=title,
        text_content=content,
        metadata={"source": source, "title": title},
    )
    return {"title": title, "source": source, "status": "indexed"}


async def search_knowledge(query: str, limit: int = 5) -> dict[str, Any]:
    knowledge = await get_knowledge()
    count = max(1, min(int(limit or 5), 10))
    # Agno 的 asearch 在部分 PgVector/线程组合下会丢失 distance；这里显式走同步 search 的线程池。
    docs = await asyncio.to_thread(knowledge.search, query, max_results=count)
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
                "chunks": int(row.chunks),
                "updated_at": row.updated_at.isoformat() if row.updated_at else None,
            }
        )
    return {"total": len(items), "items": items}


async def delete_document(name: str) -> dict[str, Any]:
    knowledge = await get_knowledge()
    ok = await asyncio.to_thread(knowledge.vector_db.delete_by_name, name)
    return {"name": name, "deleted": bool(ok)}


async def ingest_file(filename: str, content: bytes, source: str = "upload") -> dict[str, Any]:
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
            metadata={"source": source, "title": filename, "original_name": filename},
        )
    finally:
        Path(temp_path).unlink(missing_ok=True)
    return {"title": filename, "source": source, "status": "indexed"}
