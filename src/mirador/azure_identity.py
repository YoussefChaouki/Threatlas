"""Credentials for OpenAI and Postgres: API keys locally, managed identity on Azure.

Setting ``AZURE_MANAGED_IDENTITY_CLIENT_ID`` switches every client to
short-lived Entra tokens, so a deployment holds no model or database secret.
An explicit ``OPENAI_API_KEY`` still wins for the models: it is the fallback
when the Azure subscription does not offer a suitable one.
"""

from __future__ import annotations

import asyncio
import ssl
from collections.abc import Awaitable, Callable
from functools import lru_cache
from typing import Any, Final

from mirador.exceptions import MiradorBaseError
from mirador.settings import Settings, get_settings

OPENAI_SCOPE: Final[str] = "https://ai.azure.com/.default"
POSTGRES_SCOPE: Final[str] = "https://ossrdbms-aad.database.windows.net/.default"

AsyncToken = Callable[[], Awaitable[str]]


@lru_cache(maxsize=1)
def _credential(client_id: str) -> Any:  # noqa: ANN401
    from azure.identity import ManagedIdentityCredential

    return ManagedIdentityCredential(client_id=client_id)


def get_token(client_id: str, scope: str) -> str:
    """Return an Entra token; azure-identity caches and renews it."""
    return str(_credential(client_id).get_token(scope).token)


def _async_token(client_id: str, scope: str) -> AsyncToken:
    async def _fetch() -> str:
        return await asyncio.to_thread(get_token, client_id, scope)

    return _fetch


def openai_client_args() -> dict[str, Any]:
    """Return ``api_key`` and ``base_url`` for any OpenAI-compatible client."""
    settings = get_settings()
    args: dict[str, Any] = {"base_url": settings.openai_base_url or None}
    if settings.openai_api_key is not None:
        args["api_key"] = settings.openai_api_key.get_secret_value()
    elif settings.azure_managed_identity_client_id:
        args["api_key"] = _async_token(settings.azure_managed_identity_client_id, OPENAI_SCOPE)
    else:
        raise MiradorBaseError(
            "Set OPENAI_API_KEY, or AZURE_MANAGED_IDENTITY_CLIENT_ID on Azure.",
        )
    return args


def openai_subprocess_env(settings: Settings) -> dict[str, str]:
    """Return the same credentials as environment variables for an MCP server.

    The child gets a token rather than access to the identity itself. Servers
    live for one research pass, far less than a token's lifetime.
    """
    env: dict[str, str] = {}
    if settings.openai_api_key is not None:
        env["OPENAI_API_KEY"] = settings.openai_api_key.get_secret_value()
    elif settings.azure_managed_identity_client_id:
        env["OPENAI_API_KEY"] = get_token(settings.azure_managed_identity_client_id, OPENAI_SCOPE)
    if settings.openai_base_url:
        env["OPENAI_BASE_URL"] = settings.openai_base_url
    return env


def postgres_connect_args() -> dict[str, Any]:
    """Return extra asyncpg arguments; empty when the DSN holds the password."""
    client_id = get_settings().azure_managed_identity_client_id
    if not client_id:
        return {}
    return {
        "password": _async_token(client_id, POSTGRES_SCOPE),
        "ssl": ssl.create_default_context(),
    }
