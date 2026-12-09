"""Agno Guardrails 配置测试。"""

from agno.guardrails import PIIDetectionGuardrail, PromptInjectionGuardrail

from app.utils.ai_factory import AgnoFactory


def test_guardrails_are_configured() -> None:
    guards = AgnoFactory._GUARDRAILS
    assert any(isinstance(g, PromptInjectionGuardrail) for g in guards)
    pii = next(g for g in guards if isinstance(g, PIIDetectionGuardrail))
    assert pii.mask_pii is True
    assert "CN_PHONE" in pii.pii_patterns
