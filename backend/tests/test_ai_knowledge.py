"""知识库配置门禁测试。"""

import pytest

from app.config.setting import settings
from app.modules.task.ai.knowledge.service import get_knowledge


@pytest.mark.asyncio
async def test_knowledge_requires_vector_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "VECTOR_DATABASE_URL", "", raising=False)
    with pytest.raises(RuntimeError, match="VECTOR_DATABASE_URL"):
        await get_knowledge()
