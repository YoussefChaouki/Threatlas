"""MCP client wrapper used by Threatlas agents to invoke MCP server tools."""

from threatlas.mcp.client import MCPClient
from threatlas.mcp.tool_registry import TOOL_REGISTRY, get_server_for_tool

__all__ = ["MCPClient", "TOOL_REGISTRY", "get_server_for_tool"]
