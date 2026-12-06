"""Typed exceptions for the Threatlas pipeline."""


class ThreatlasBaseError(Exception):
    """Base class for all Threatlas exceptions."""


class AgentError(ThreatlasBaseError):
    """Raised by agent nodes when processing fails."""


class MemoryLayerError(ThreatlasBaseError):
    """Raised by the memory layer (Redis / pgvector)."""


class MCPClientError(ThreatlasBaseError):
    """Raised by the MCP client when a server call fails."""


class PipelineTimeoutError(ThreatlasBaseError):
    """Raised when the pipeline exceeds the configured time limit."""
