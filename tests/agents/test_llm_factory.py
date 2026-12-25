"""The LLM factory must send parameters the configured model accepts."""

from __future__ import annotations

import pytest

from mirador.agents import base
from mirador.settings import Settings


@pytest.mark.parametrize(
    ("effort", "expected"),
    [
        (None, {"temperature": 0.0}),
        ("", {"temperature": 0.0}),
        ("none", {"temperature": 0.0, "reasoning_effort": "none"}),
        ("low", {"reasoning_effort": "low"}),
    ],
)
def test_temperature_is_dropped_when_reasoning_is_on(
    monkeypatch: pytest.MonkeyPatch, effort: str | None, expected: dict[str, object]
) -> None:
    settings = Settings(openai_api_key="sk", llm_reasoning_effort=effort)  # type: ignore[arg-type]
    monkeypatch.setattr(base, "get_settings", lambda: settings)

    payload = base.AgentBase._get_llm()._get_request_payload("hi")

    sent = {
        k: payload[k] for k in ("temperature", "reasoning_effort") if payload.get(k) is not None
    }
    assert sent == expected


def test_gpt_4_models_never_receive_a_reasoning_effort(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = Settings(openai_api_key="sk", llm_model="gpt-4o")  # type: ignore[arg-type]
    monkeypatch.setattr(base, "get_settings", lambda: settings)

    payload = base.AgentBase._get_llm()._get_request_payload("hi")

    assert payload["temperature"] == 0.0
    assert payload.get("reasoning_effort") is None
