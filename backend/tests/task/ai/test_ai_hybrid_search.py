"""中文 hybrid 检索的词项与 reranker 测试。"""

from agno.knowledge.document import Document

from app.modules.task.ai.knowledge.pgvector_hybrid import ChineseLexicalReranker, query_terms


def test_query_terms_extracts_chinese_ngrams_and_english() -> None:
    terms = query_terms("忘记密码 reset password")
    assert "忘记" in terms
    assert "密码" in terms
    assert "reset" in terms
    assert "password" in terms


def test_lexical_reranker_boosts_exact_title_match() -> None:
    docs = [
        Document(id="1", name="权限说明", content="角色权限变更后需要重新登录", meta_data={"similarity_score": 0.9}),
        Document(id="2", name="密码重置说明", content="忘记密码请联系管理员", meta_data={"similarity_score": 0.5}),
    ]
    ranked = ChineseLexicalReranker().rerank("忘记密码", docs)
    assert ranked[0].name == "密码重置说明"


async def test_retrieval_eval_hit_and_mrr(monkeypatch) -> None:
    from app.modules.task.ai.knowledge import service

    async def fake_search(query, limit=5, auth=None):
        titles = ["A", "B"] if query == "q1" else ["C", "D"]
        return {"items": [{"title": t, "content": "", "source": "test"} for t in titles]}

    monkeypatch.setattr(service, "search_knowledge", fake_search)
    result = await service.evaluate_retrieval(
        None,
        [
            {"query": "q1", "expected_title": "B"},
            {"query": "q2", "expected_title": "C"},
            {"query": "q3", "expected_title": "X"},
        ],
        top_k=2,
    )
    assert result["total"] == 3
    assert result["hit_rate"] == 0.6667
    assert result["mrr"] == 0.5
