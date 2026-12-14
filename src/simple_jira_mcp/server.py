"""MCP server instance, entry point, and the read-only tools."""

import asyncio
import logging
import sys
from importlib.metadata import version

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.tools import Tool
from mcp.types import CallToolResult, ToolAnnotations

from simple_jira_mcp import schemas
from simple_jira_mcp.app import (
    INSTRUCTIONS,
    READ_ONLY,
    lifespan,
    log_call,
    strict_tool,
    tool_result,
)
from simple_jira_mcp.config import load_configs
from simple_jira_mcp.sprint_tools import SPRINT_TOOLS
from simple_jira_mcp.tools.configs import list_configs as _list_configs
from simple_jira_mcp.tools.issue import get_issue as _get_issue
from simple_jira_mcp.tools.search import search_issues as _search_issues
from simple_jira_mcp.tools.sprint import list_boards as _list_boards
from simple_jira_mcp.tools.sprint import list_sprints as _list_sprints
from simple_jira_mcp.tools.user import get_current_user as _get_current_user
from simple_jira_mcp.tools.user import (
    search_assignable_users as _search_assignable_users,
)
from simple_jira_mcp.tools.workflow import get_transitions as _get_transitions
from simple_jira_mcp.write_tools import WRITE_TOOLS

logger = logging.getLogger(__name__)


async def list_configs() -> CallToolResult:
    """List configured Jira instances."""
    log_call("list_configs")
    return tool_result(await _list_configs())


async def search_issues(
    jql: schemas.Jql,
    config_id: schemas.ConfigId = None,
    limit: schemas.Limit = 50,
    next_page_token: schemas.NextPageToken = None,
    fields: schemas.SearchFields = None,
) -> CallToolResult:
    """Search for Jira issues using JQL."""
    log_call("search_issues", config_id=config_id)
    return tool_result(
        await _search_issues(
            jql,
            config_id=config_id,
            limit=limit,
            next_page_token=next_page_token,
            fields=fields,
        )
    )


async def get_issue(
    issue_key: schemas.IssueKey,
    config_id: schemas.ConfigId = None,
    include_comments: schemas.IncludeComments = True,
    include_attachments: schemas.IncludeAttachments = True,
) -> CallToolResult:
    """Get detailed information for a single issue."""
    log_call("get_issue", issue_key=issue_key, config_id=config_id)
    return tool_result(
        await _get_issue(
            issue_key,
            config_id=config_id,
            include_comments=include_comments,
            include_attachments=include_attachments,
        )
    )


async def get_transitions(
    issue_key: schemas.IssueKey, config_id: schemas.ConfigId = None
) -> CallToolResult:
    """Get available transitions and transition screen fields."""
    log_call("get_transitions", issue_key=issue_key, config_id=config_id)
    return tool_result(await _get_transitions(issue_key, config_id=config_id))


async def get_current_user(config_id: schemas.ConfigId = None) -> CallToolResult:
    """Get the authenticated Jira user."""
    log_call("get_current_user", config_id=config_id)
    return tool_result(await _get_current_user(config_id=config_id))


async def search_assignable_users(
    project_key: schemas.UserProjectKey = None,
    issue_key: schemas.UserIssueKey = None,
    query: schemas.UserQuery = None,
    limit: schemas.UserLimit = 50,
    config_id: schemas.ConfigId = None,
) -> CallToolResult:
    """Search users assignable to an issue or project."""
    log_call(
        "search_assignable_users",
        project_key=project_key,
        issue_key=issue_key,
        config_id=config_id,
    )
    return tool_result(
        await _search_assignable_users(
            project_key=project_key,
            issue_key=issue_key,
            query=query,
            limit=limit,
            config_id=config_id,
        )
    )


async def list_boards(
    project_key: schemas.BoardProjectKey = None,
    board_type: schemas.BoardTypeFilter = None,
    config_id: schemas.ConfigId = None,
) -> CallToolResult:
    """List Agile boards."""
    log_call("list_boards", project_key=project_key, config_id=config_id)
    return tool_result(
        await _list_boards(
            project_key=project_key,
            board_type=board_type,
            config_id=config_id,
        )
    )


async def list_sprints(
    project_key: schemas.SprintProjectKey = None,
    board_id: schemas.BoardId = None,
    state: schemas.SprintStates = "active,future",
    config_id: schemas.ConfigId = None,
) -> CallToolResult:
    """List sprints of a board or project."""
    log_call("list_sprints", project_key=project_key, config_id=config_id)
    return tool_result(
        await _list_sprints(
            project_key=project_key,
            board_id=board_id,
            state=state,
            config_id=config_id,
        )
    )


READ_TOOLS: list[Tool] = [
    strict_tool(
        list_configs,
        title="List Jira configurations",
        description="List configured Jira instances and their config_id values.",
        annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
    ),
    strict_tool(
        search_issues,
        title="Search Jira issues",
        description=(
            "Search issues using JQL. Include at least one bounding clause: project, "
            "status, assignee, reporter, priority, type/issuetype, key, id, or "
            "created/updated/resolved. A project filter is optional. "
            'Quote JQL reserved values, for example project = "ON".'
        ),
        annotations=READ_ONLY,
    ),
    strict_tool(
        get_issue,
        title="Get Jira issue",
        description="Get full details for a Jira issue by key (e.g., ONE-123).",
        annotations=READ_ONLY,
    ),
    strict_tool(
        get_transitions,
        title="Get Jira issue transitions",
        description=(
            "Get available transitions for a Jira issue. Returns transition IDs, "
            "names, target statuses, and screen fields with required flags and "
            "allowed values."
        ),
        annotations=READ_ONLY,
    ),
    strict_tool(
        get_current_user,
        title="Get current Jira user",
        description=(
            "Get the authenticated Jira user's account_id and display_name. "
            "Use account_id with assign_issue, create_issue, or update_issue."
        ),
        annotations=READ_ONLY,
    ),
    strict_tool(
        search_assignable_users,
        title="Search assignable Jira users",
        description=(
            "Search users who can be assigned to an issue or project. Give "
            "project_key or issue_key (issue_key takes precedence), plus an "
            "optional name/email query. Use account_id with assign_issue."
        ),
        annotations=READ_ONLY,
    ),
    strict_tool(
        list_boards,
        title="List Jira boards",
        description=(
            "List Agile boards, optionally filtered by project_key and board_type "
            "(scrum, kanban, simple). Use a board id with list_sprints or "
            "create_sprint."
        ),
        annotations=READ_ONLY,
    ),
    strict_tool(
        list_sprints,
        title="List Jira sprints",
        description=(
            "List sprints of a Jira board, or of every board in a project, using the "
            "Agile API. Give project_key or board_id. state is a comma-separated "
            "filter of active, future, closed. Returns sprint id, name, state, "
            "startDate, endDate, completeDate, goal, boardId, and boardName."
        ),
        annotations=READ_ONLY,
    ),
]

mcp = MCPServer(
    name="jira",
    version=version("simple-jira-mcp"),
    instructions=INSTRUCTIONS,
    lifespan=lifespan,
    # The read tools come last, as they did when they were registered after
    # the write tools, so the tools/list order stays the same.
    tools=[*WRITE_TOOLS, *SPRINT_TOOLS, *READ_TOOLS],
)


async def main() -> None:
    """Run the MCP server."""
    # Stdout is the JSON-RPC channel, so all logging goes to stderr. force=True
    # replaces the handler MCPServer installs when it is constructed.
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        stream=sys.stderr,
        force=True,
    )

    try:
        load_configs()
    except ValueError as e:
        logger.error("Failed to load configuration: %s", e)
        sys.exit(1)

    logger.info("Starting Jira MCP server...")
    await mcp.run_stdio_async()


def run() -> None:
    """Console-script entry point."""
    asyncio.run(main())


if __name__ == "__main__":
    run()
