"""Bound the byte framing before handing input to the pinned MCP SDK."""

import logging
import sys
from collections.abc import Sequence
from typing import IO, Any, BinaryIO, cast

import anyio
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.server.stdio import stdio_server
from mcp.types import ContentBlock, JSONRPCMessage, JSONRPCRequest
from pydantic import ValidationError

MAX_FRAME_BYTES = 65_536
MAX_SESSION_REQUESTS = 4096
MAX_REQUEST_ID_LENGTH = 128
logger = logging.getLogger(__name__)


class BoundedInput:
    def __init__(self, stream: BinaryIO):
        self.stream = stream
        self.rejected = False
        self.ids: set[int | str] = set()

    def readline(self, size: int | None = -1, /) -> str:
        if self.rejected:
            return ""
        raw = self.stream.readline(MAX_FRAME_BYTES + 1)
        if not raw:
            return ""
        if len(raw) <= MAX_FRAME_BYTES and raw.endswith(b"\n"):
            try:
                return self.accept(raw.decode("utf-8"))
            except UnicodeDecodeError:
                logger.warning("Closing stdio session after invalid UTF-8.")
        else:
            logger.warning("Closing stdio session after an oversized or unterminated frame.")
        self.rejected = True
        return ""

    def accept(self, frame: str) -> str:
        try:
            message = JSONRPCMessage.model_validate_json(frame).root
        except ValidationError:
            # The SDK owns protocol error handling. CLI logging excludes raw SDK diagnostics.
            return frame
        if isinstance(message, JSONRPCRequest):
            request_id = message.id
            if (
                request_id in self.ids
                or len(self.ids) >= MAX_SESSION_REQUESTS
                or (isinstance(request_id, str) and len(request_id) > MAX_REQUEST_ID_LENGTH)
            ):
                logger.warning("Closing stdio session after an invalid or exhausted request ID.")
                self.rejected = True
                return ""
            self.ids.add(request_id)
        return frame


class LocalFastMCP(FastMCP):
    async def call_tool(
        self, name: str, arguments: dict[str, Any]
    ) -> Sequence[ContentBlock] | dict[str, Any]:
        try:
            return await super().call_tool(name, arguments)
        except ToolError:
            # SDK ToolError messages can contain input values or internal exception text.
            raise ToolError("Unknown tool, invalid arguments, or tool execution failed.") from None

    async def run_stdio_async(self) -> None:
        # FastMCP 1.30 delegates to this SDK server. Inject only a bounded text input
        # so the SDK still handles JSON-RPC, logging-independent errors and lifecycle.
        async with stdio_server(
            stdin=anyio.wrap_file(cast(IO[str], BoundedInput(sys.stdin.buffer)))
        ) as (
            reader,
            writer,
        ):
            await self._mcp_server.run(
                reader, writer, self._mcp_server.create_initialization_options()
            )


def configure_stdio_logging() -> None:
    handler = logging.StreamHandler(sys.stderr)
    # The SDK's validation diagnostics can embed raw messages, including in root logger records.
    handler.addFilter(lambda record: record.name == __name__)
    logging.basicConfig(level=logging.WARNING, handlers=[handler], force=True)
