"""Server settings and the helpers shared by tool registrations."""

import json
import logging
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.tools import Tool
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import BaseModel, ConfigDict, create_model

from simple_jira_mcp.jira.client import close_clients
from simple_jira_mcp.utils.errors import ToolResult

logger = logging.getLogger(__name__)

INSTRUCTIONS = (
    "Use these tools to work with Jira Cloud. Every tool except list_configs "
    "accepts an optional config_id. Omit it to use the default instance. "
    "Call list_configs to see the available instances. search_issues needs a "
    "bounded JQL query. Call get_transitions before transition_issue to learn "
    "the valid transitions and screen fields. Use search_assignable_users or "
    "get_current_user to find account IDs for assign_issue, and list_boards "
    "or list_sprints to find board and sprint IDs."
)

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=True)
WRITE = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=False,
    idempotent_hint=False,
    open_world_hint=True,
)
# Overwrites or removes existing data; repeating the call changes nothing more.
DESTRUCTIVE = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=True,
    idempotent_hint=True,
    open_world_hint=True,
)
# Overwrites existing data; repeating the call can change more, such as running
# another workflow transition or posting its comment again.
OVERWRITE = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=True,
    idempotent_hint=False,
    open_world_hint=True,
)


@asynccontextmanager
async def lifespan(_: MCPServer[None]) -> AsyncGenerator[None]:
    """Close pooled Jira HTTP connections on shutdown."""
    try:
        yield
    finally:
        await close_clients()


class _ForbidExtra(BaseModel):
    """Mixin config that rejects arguments the tool does not declare."""

    model_config = ConfigDict(extra="forbid")


def strict_tool(
    fn: Callable[..., Any],
    *,
    title: str,
    description: str,
    annotations: ToolAnnotations,
) -> Tool:
    """Build a tool whose schema and validation reject undeclared arguments.

    The SDK ignores unknown arguments by default, so a misspelt optional
    argument would silently fall back to its default.
    """
    tool = Tool.from_function(
        fn, title=title, description=description, annotations=annotations
    )
    arg_model = tool.fn_metadata.arg_model
    strict_model = create_model(arg_model.__name__, __base__=(arg_model, _ForbidExtra))
    return tool.model_copy(
        update={
            "parameters": strict_model.model_json_schema(by_alias=True),
            "fn_metadata": tool.fn_metadata.model_copy(
                update={"arg_model": strict_model}
            ),
        }
    )


def log_call(tool: str, **context: str | None) -> None:
    """Log a tool invocation with its identifying arguments."""
    details = ", ".join(
        f"{key}={'default' if value is None else value}"
        for key, value in context.items()
    )
    logger.info("%s invoked (%s)", tool, details or "no arguments")


def tool_result(payload: ToolResult) -> CallToolResult:
    """Wrap a tool payload, setting the protocol error flag for error payloads."""
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(payload, indent=2))],
        structured_content=payload,
        is_error=bool(payload.get("isError")),
    )
