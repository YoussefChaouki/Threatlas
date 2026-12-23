"""Boot the real MCP servers over stdio — no mocks, no network."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.check_mcp_servers import list_server_tools
from threatlas.mcp import TOOL_REGISTRY
from threatlas.mcp.client import _default_server_configs
from threatlas.settings import Settings

_SERVERS_DIR = Path(__file__).resolve().parents[2] / "mcp_servers"


@pytest.mark.parametrize("server", sorted(set(TOOL_REGISTRY.values())))
async def test_server_starts_and_exposes_registered_tools(server: str) -> None:
    tools = await list_server_tools(_SERVERS_DIR / server)
    assert tools == {tool for tool, owner in TOOL_REGISTRY.items() if owner == server}


def test_servers_receive_only_the_credentials_they_need(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(openai_api_key="sk-openai", nvd_api_key="nvd-key")  # type: ignore[arg-type]
    monkeypatch.setattr("threatlas.mcp.client.get_settings", lambda: settings)

    configs = _default_server_configs()

    assert configs["atlas"].env == {"OPENAI_API_KEY": "sk-openai"}
    assert configs["nvd"].env == {"NVD_API_KEY": "nvd-key"}
    assert configs["arxiv"].env == {}
