"""Typed exceptions for the Mirador pipeline."""


class MiradorBaseError(Exception):
    """Base class for all Mirador exceptions."""


class AgentError(MiradorBaseError):
    """Raised by agent nodes when processing fails."""


class MemoryLayerError(MiradorBaseError):
    """Raised by the memory layer (Redis / pgvector)."""


class MCPClientError(MiradorBaseError):
    """Raised by the MCP client when a server call fails."""


class PipelineTimeoutError(MiradorBaseError):
    """Raised when the pipeline exceeds the configured time limit."""
