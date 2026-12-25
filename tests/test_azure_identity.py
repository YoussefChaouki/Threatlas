"""Managed identity must replace every secret, and API keys must keep working."""

from __future__ import annotations

from typing import Any

import pytest

from mirador import azure_identity
from mirador.exceptions import MiradorBaseError
from mirador.settings import Settings


def _use(monkeypatch: pytest.MonkeyPatch, **values: Any) -> None:
    settings = Settings(_env_file=None, **values)
    monkeypatch.setattr(azure_identity, "get_settings", lambda: settings)
    monkeypatch.setattr(
        azure_identity, "get_token", lambda client_id, scope: f"{client_id}@{scope}"
    )


def test_api_key_is_used_without_a_managed_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    _use(monkeypatch, openai_api_key="sk-local")

    assert azure_identity.openai_client_args() == {"api_key": "sk-local", "base_url": None}
    assert azure_identity.openai_subprocess_env(azure_identity.get_settings()) == {
        "OPENAI_API_KEY": "sk-local"
    }
    assert azure_identity.postgres_connect_args() == {}


async def test_managed_identity_replaces_every_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    url = "https://x.openai.azure.com/openai/v1/"
    _use(
        monkeypatch,
        openai_base_url=url,
        azure_managed_identity_client_id="id-1",
    )

    client = azure_identity.openai_client_args()
    assert client["base_url"] == url
    assert await client["api_key"]() == "id-1@https://ai.azure.com/.default"
    assert azure_identity.openai_subprocess_env(azure_identity.get_settings()) == {
        "OPENAI_API_KEY": "id-1@https://ai.azure.com/.default",
        "OPENAI_BASE_URL": url,
    }
    postgres = azure_identity.postgres_connect_args()
    assert await postgres["password"]() == (
        "id-1@https://ossrdbms-aad.database.windows.net/.default"
    )
    assert postgres["ssl"].check_hostname


async def test_an_explicit_key_is_a_fallback_for_the_models_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _use(monkeypatch, openai_api_key="sk-direct", azure_managed_identity_client_id="id-1")

    settings = azure_identity.get_settings()
    assert azure_identity.openai_client_args()["api_key"] == "sk-direct"
    assert azure_identity.openai_subprocess_env(settings) == {"OPENAI_API_KEY": "sk-direct"}
    assert "password" in azure_identity.postgres_connect_args()


def test_missing_credentials_fail_with_an_explicit_message(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    _use(monkeypatch)

    with pytest.raises(MiradorBaseError, match="OPENAI_API_KEY"):
        azure_identity.openai_client_args()
