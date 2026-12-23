"""Start every bundled MCP server over stdio and list its tools.

Catches what mocked unit tests cannot: a server that no longer imports or
boots with the installed dependencies. Needs no network and no API key, so
it runs both in CI and inside the built Docker image.

Run:

    python scripts/check_mcp_servers.py [servers_dir]
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

_START_TIMEOUT_SECONDS = 30
_DEFAULT_DIR = Path(__file__).resolve().parent.parent / "mcp_servers"


async def list_server_tools(server_dir: Path) -> set[str]:
    """Boot the server in ``server_dir`` and return the tool names it exposes."""
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(server_dir / "server.py")],
        cwd=str(server_dir),
    )
    async with asyncio.timeout(_START_TIMEOUT_SECONDS):
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return {tool.name for tool in (await session.list_tools()).tools}


async def main(servers_dir: Path) -> int:
    """Check every server; return a non-zero exit code if any fails to start."""
    server_dirs = sorted(p.parent for p in servers_dir.glob("*/server.py"))
    if not server_dirs:
        print(f"no MCP server found under {servers_dir}")
        return 1
    failed = 0
    for server_dir in server_dirs:
        try:
            tools = await list_server_tools(server_dir)
        except Exception as exc:
            failed += 1
            print(f"FAIL {server_dir.name}: {type(exc).__name__}: {exc}")
        else:
            print(f"ok   {server_dir.name}: {', '.join(sorted(tools))}")
    return 1 if failed else 0


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else _DEFAULT_DIR
    sys.exit(asyncio.run(main(target)))
