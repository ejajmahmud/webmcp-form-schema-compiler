"""WebMCP Form Schema Compiler using Python stdlib html.parser."""
from .core import (
    WebMcpCompileError,
    WebMcpFormParser,
    WebMcpToolParam,
    WebMcpToolSpec,
    compile_webmcp_forms,
)

__version__ = "0.1.0"
__all__ = [
    "WebMcpCompileError",
    "WebMcpFormParser",
    "WebMcpToolParam",
    "WebMcpToolSpec",
    "compile_webmcp_forms",
]
