"""适合中文的 PgVector 混合检索。

Agno 原生 hybrid_search 依赖 PostgreSQL to_tsvector('english'|'simple')，
中文没有空格分词，关键词分支基本不命中。这里保留 PgVector 的存储/向量能力，
用 n-gram ILIKE 做中英文关键词召回，再用 RRF 与向量结果融合。
"""

from __future__ import annotations

import re
from typing import Any

from agno.knowledge.document import Document
from agno.knowledge.reranker.base import Reranker
from agno.vectordb.pgvector import PgVector
from sqlalchemy import or_, select


def query_terms(query: str, max_terms: int = 12) -> list[str]:
    """提取中文 2-4 字 n-gram 与英文单词，供 ILIKE 关键词召回。"""
    text = (query or "").strip().lower()
    if not text:
        return []
    words = re.findall(r"[a-z0-9_]{2,}", text)
    cleaned = re.sub(r"[^\u4e00-\u9fff]", "", text)
    grams: list[str] = []
    for size in (2, 3, 4):
        grams.extend(cleaned[i : i + size] for i in range(0, max(0, len(cleaned) - size + 1)))
    # 去重并保持顺序，优先长词，减少无意义高频字组合
    seen: set[str] = set()
    terms: list[str] = []
    for term in [*words, *sorted(set(grams), key=len, reverse=True)]:
        if term not in seen:
            seen.add(term)
            terms.append(term)
    return terms[:max_terms]


class ChineseHybridPgVector(PgVector):
    """向量 + 中文关键词混合检索，不依赖 zhparser。"""

    def hybrid_search(
        self,
        query: str,
        limit: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[Document]:
        vector_docs = self.vector_search(query=query, limit=max(limit * 2, 10), filters=filters)
        terms = query_terms(query)
        keyword_docs: list[Document] = []
        if terms:
            conditions = [self.table.c.content.ilike(f"%{term}%") for term in terms]
            conditions.extend(self.table.c.name.ilike(f"%{term}%") for term in terms)
            stmt = select(
                self.table.c.id,
                self.table.c.name,
                self.table.c.meta_data,
                self.table.c.content,
                self.table.c.embedding,
                self.table.c.usage,
            ).where(or_(*conditions))
            if filters:
                stmt = stmt.where(self.table.c.meta_data.contains(filters))
            stmt = stmt.limit(max(limit * 3, 15))
            with self.Session() as session:
                rows = session.execute(stmt).all()
            for row in rows:
                keyword_docs.append(
                    Document(
                        id=row.id,
                        name=row.name,
                        meta_data=dict(row.meta_data or {}),
                        content=row.content,
                        embedder=self.embedder,
                        embedding=row.embedding,
                        usage=row.usage,
                    )
                )

        # Reciprocal Rank Fusion：排名越靠前权重越高，避免不同分数量纲不可比
        scores: dict[str, float] = {}
        docs_by_id: dict[str, Document] = {}
        for rank, doc in enumerate(vector_docs):
            key = doc.id or doc.content or ""
            docs_by_id[key] = doc
            scores[key] = scores.get(key, 0.0) + 1.0 / (60 + rank + 1)
        for rank, doc in enumerate(keyword_docs):
            key = doc.id or doc.content or ""
            docs_by_id[key] = doc
            scores[key] = scores.get(key, 0.0) + 1.0 / (60 + rank + 1)

        ordered = sorted(scores, key=scores.get, reverse=True)[:limit]
        result = []
        for key in ordered:
            doc = docs_by_id[key]
            meta = dict(doc.meta_data or {})
            meta["similarity_score"] = scores[key]
            doc.meta_data = meta
            result.append(doc)
        if self.reranker is not None:
            result = self.reranker.rerank(query=query, documents=result)
        return result


class ChineseLexicalReranker(Reranker):
    """无外部模型依赖的中文词面重排。

    RRF 已经融合向量/关键词，这里再用查询词在标题和正文中的覆盖率做轻量重排，
    避免“语义相近但关键词完全没命中”的文档排在精确匹配前。
    """

    def rerank(self, query: str, documents: list[Document]) -> list[Document]:
        terms = query_terms(query, max_terms=16)
        if not terms:
            return documents

        def score(doc: Document) -> float:
            text = f"{doc.name or ''}\n{doc.content or ''}".lower()
            hits = sum(1 for term in terms if term in text)
            coverage = hits / max(1, len(terms))
            base = float((doc.meta_data or {}).get("similarity_score") or 0.0)
            return base * 0.7 + coverage * 0.3

        return sorted(documents, key=score, reverse=True)
