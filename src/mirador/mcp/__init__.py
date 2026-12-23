"""MCP client wrapper used by Mirador agents to invoke MCP server tools."""

from mirador.mcp.client import MCPClient
from mirador.mcp.tool_registry import TOOL_REGISTRY, get_server_for_tool

__all__ = ["MCPClient", "TOOL_REGISTRY", "get_server_for_tool"]
