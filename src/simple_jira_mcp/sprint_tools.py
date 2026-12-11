"""Registration of the Agile sprint and backlog write tools."""

from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult

from simple_jira_mcp import schemas
from simple_jira_mcp.app import DESTRUCTIVE, WRITE, log_call, tool_result
from simple_jira_mcp.tools.sprint import close_sprint as _close_sprint
from simple_jira_mcp.tools.sprint import create_sprint as _create_sprint
from simple_jira_mcp.tools.sprint import (
    move_issues_to_backlog as _move_issues_to_backlog,
)
from simple_jira_mcp.tools.sprint import (
    move_issues_to_sprint as _move_issues_to_sprint,
)
from simple_jira_mcp.tools.sprint import start_sprint as _start_sprint
from simple_jira_mcp.tools.sprint import update_sprint as _update_sprint


async def create_sprint(
    board_id: schemas.RequiredBoardId,
    name: schemas.SprintName,
    start_date: schemas.SprintStartDate = None,
    end_date: schemas.SprintEndDate = None,
    goal: schemas.SprintGoal = None,
    config_id: schemas.ConfigId = None,
) -> CallToolResult:
    """Create a future sprint on a board."""
    log_call("create_sprint", board_id=str(board_id), config_id=config_id)
    return tool_result(
        await _create_sprint(
            board_id,
            name,
            start_date=start_date,
            end_date=end_date,
            goal=goal,
            config_id=config_id,
        )
    )


async def update_sprint(
    sprint_id: schemas.SprintId,
    name: schemas.NewSprintName = None,
    start_date: schemas.SprintStartDate = None,
    end_date: schemas.SprintEndDate = None,
    goal: schemas.SprintGoal = None,
    config_id: schemas.ConfigId = None,
) -> CallToolResult:
    """Update name, dates, and/or goal of a sprint."""
    log_call("update_sprint", sprint_id=str(sprint_id), config_id=config_id)
    return tool_result(
        await _update_sprint(
            sprint_id,
            name=name,
            start_date=start_date,
            end_date=end_date,
            goal=goal,
            config_id=config_id,
        )
    )


async def start_sprint(
    sprint_id: schemas.SprintId,
    start_date: schemas.SprintStartDate = None,
    end_date: schemas.SprintEndDate = None,
    goal: schemas.SprintGoal = None,
    config_id: schemas.ConfigId = None,
) -> CallToolResult:
    """Start a future sprint."""
    log_call("start_sprint", sprint_id=str(sprint_id), config_id=config_id)
    return tool_result(
        await _start_sprint(
            sprint_id,
            start_date=start_date,
            end_date=end_date,
            goal=goal,
            config_id=config_id,
        )
    )


async def close_sprint(
    sprint_id: schemas.SprintId,
    config_id: schemas.ConfigId = None,
) -> CallToolResult:
    """Close an active sprint."""
    log_call("close_sprint", sprint_id=str(sprint_id), config_id=config_id)
    return tool_result(await _close_sprint(sprint_id, config_id=config_id))


async def move_issues_to_sprint(
    sprint_id: schemas.SprintId,
    issue_keys: schemas.IssueKeys,
    config_id: schemas.ConfigId = None,
) -> CallToolResult:
    """Move issues into a sprint."""
    log_call("move_issues_to_sprint", config_id=config_id)
    return tool_result(
        await _move_issues_to_sprint(sprint_id, issue_keys, config_id=config_id)
    )


async def move_issues_to_backlog(
    issue_keys: schemas.BacklogIssueKeys,
    config_id: schemas.ConfigId = None,
) -> CallToolResult:
    """Move issues back to the backlog."""
    log_call("move_issues_to_backlog", config_id=config_id)
    return tool_result(await _move_issues_to_backlog(issue_keys, config_id=config_id))


def register_sprint_tools(server: MCPServer[None]) -> None:
    """Register Agile sprint and backlog write tools on the server."""
    server.add_tool(
        create_sprint,
        title="Create Jira sprint",
        description=(
            "Create a future sprint on a Scrum or simple board. Get board_id "
            "from list_boards. Dates must be ISO 8601 datetimes with timezone."
        ),
        annotations=WRITE,
    )
    server.add_tool(
        update_sprint,
        title="Update Jira sprint",
        description=(
            "Update name, dates, and/or goal of a sprint. Omitted parameters stay "
            "unchanged. Closed sprints only allow name and goal updates."
        ),
        annotations=DESTRUCTIVE,
    )
    server.add_tool(
        start_sprint,
        title="Start Jira sprint",
        description=(
            "Start a future sprint. Both start_date and end_date must already be "
            "set on the sprint or passed here as ISO 8601 datetimes with timezone."
        ),
        annotations=WRITE,
    )
    server.add_tool(
        close_sprint,
        title="Close Jira sprint",
        description=(
            "Close an active sprint. Jira sets completeDate and moves incomplete "
            "issues to the backlog. Closed sprints cannot be reopened."
        ),
        annotations=DESTRUCTIVE,
    )
    server.add_tool(
        move_issues_to_sprint,
        title="Move Jira issues to sprint",
        description=(
            "Move issues into a sprint (Agile API), in batches of 50. Get the sprint "
            "ID from list_sprints. Returns the sprint ID and the moved issue keys."
        ),
        annotations=WRITE,
    )
    server.add_tool(
        move_issues_to_backlog,
        title="Move Jira issues to backlog",
        description=(
            "Move issues out of future or active sprints back to the backlog "
            "(Agile API), in batches of 50. Returns the moved issue keys."
        ),
        annotations=WRITE,
    )
