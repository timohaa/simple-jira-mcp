"""Board listing, sprint lifecycle, and sprint/backlog issue move tools."""

from simple_jira_mcp.jira.agile import CreateSprintParams, UpdateSprintParams
from simple_jira_mcp.jira.client import get_client
from simple_jira_mcp.utils.errors import (
    VALIDATION_ERROR,
    ErrorResponse,
    ToolResult,
    error_response,
    is_error,
)
from simple_jira_mcp.utils.validation import (
    ALLOWED_BOARD_TYPES,
    parse_iso_datetime,
    parse_sprint_states,
    validate_issue_key,
    validate_project_key,
)

DATE_FORMAT_HINT = "Use ISO 8601 datetime with timezone, e.g. 2026-06-01T09:00:00Z"


def _validate_positive_id(value: int, field: str) -> ErrorResponse | None:
    """Validate that an Agile board or sprint ID is a positive non-bool int."""
    if isinstance(value, bool) or value < 1:
        return error_response(VALIDATION_ERROR, f"{field} must be a positive integer")
    return None


def _sprint_scope_error(
    project_key: str | None, board_id: int | None
) -> ErrorResponse | None:
    """Return a validation error for the project/board selector, if invalid."""
    if board_id is not None:
        return _validate_positive_id(board_id, "board_id")
    if not (project_key and project_key.strip()):
        return error_response(
            VALIDATION_ERROR, "Either project_key or board_id is required"
        )
    key = project_key.strip().upper()
    if not validate_project_key(key):
        return error_response(
            VALIDATION_ERROR,
            f"Invalid project key format: '{key}'. Expected format: PROJECT",
        )
    return None


def _validate_sprint_dates(
    start_date: str | None, end_date: str | None
) -> tuple[str | None, str | None] | ErrorResponse:
    """Validate optional sprint timestamps and ensure end_date follows start_date."""
    start_parsed = None
    if start_date is not None:
        start_parsed = parse_iso_datetime(start_date)
        if start_parsed is None:
            return error_response(
                VALIDATION_ERROR,
                f"Invalid start_date: '{start_date}'. {DATE_FORMAT_HINT}",
            )
    end_parsed = None
    if end_date is not None:
        end_parsed = parse_iso_datetime(end_date)
        if end_parsed is None:
            return error_response(
                VALIDATION_ERROR, f"Invalid end_date: '{end_date}'. {DATE_FORMAT_HINT}"
            )
    if (
        start_parsed is not None
        and end_parsed is not None
        and (end_parsed[0] <= start_parsed[0])
    ):
        return error_response(VALIDATION_ERROR, "end_date must be after start_date")
    return (
        start_parsed[1] if start_parsed is not None else None,
        end_parsed[1] if end_parsed is not None else None,
    )


def _normalize_issue_keys(issue_keys: list[str]) -> list[str] | ErrorResponse:
    """Trim, upper-case, de-duplicate, and validate a non-empty issue key list."""
    keys = list(dict.fromkeys(key.strip().upper() for key in issue_keys))
    if not keys:
        return error_response(VALIDATION_ERROR, "At least one issue key is required")
    for key in keys:
        if not validate_issue_key(key):
            return error_response(
                VALIDATION_ERROR,
                f"Invalid issue key format: '{key}'. Expected format: PROJECT-123",
            )
    return keys


async def list_boards(
    project_key: str | None = None,
    board_type: str | None = None,
    config_id: str | None = None,
) -> ToolResult:
    """List Agile boards, optionally filtered by project and board type."""
    normalized_key: str | None = None
    if project_key is not None:
        normalized_key = project_key.strip().upper()
        if not normalized_key or not validate_project_key(normalized_key):
            return error_response(
                VALIDATION_ERROR,
                f"Invalid project key format: '{normalized_key}'. "
                "Expected format: PROJECT",
            )
    normalized_type: str | None = None
    if board_type is not None:
        normalized_type = board_type.strip().lower()
        if normalized_type not in ALLOWED_BOARD_TYPES:
            return error_response(
                VALIDATION_ERROR,
                f"Invalid board_type: '{board_type}'. Use scrum, kanban, or simple",
            )
    client = get_client(config_id)
    if is_error(client):
        return client
    return await client.list_boards(
        project_key=normalized_key, board_type=normalized_type
    )


async def list_sprints(
    project_key: str | None = None,
    board_id: int | None = None,
    state: str = "active,future",
    config_id: str | None = None,
) -> ToolResult:
    """List sprints of a board, or of every board in a project."""
    scope_error = _sprint_scope_error(project_key, board_id)
    if scope_error is not None:
        return scope_error
    states = parse_sprint_states(state)
    if states is None:
        return error_response(
            VALIDATION_ERROR,
            f"Invalid state: '{state}'. Use a comma-separated list of "
            "active, future, closed",
        )
    client = get_client(config_id)
    if is_error(client):
        return client
    key = project_key.strip().upper() if project_key and board_id is None else None
    return await client.list_sprints(project_key=key, board_id=board_id, states=states)


async def create_sprint(
    board_id: int,
    name: str,
    start_date: str | None = None,
    end_date: str | None = None,
    goal: str | None = None,
    config_id: str | None = None,
) -> ToolResult:
    """Create a future sprint on a board."""
    id_error = _validate_positive_id(board_id, "board_id")
    if id_error is not None:
        return id_error
    name = name.strip()
    if not name:
        return error_response(VALIDATION_ERROR, "Sprint name is required")
    dates = _validate_sprint_dates(start_date, end_date)
    if is_error(dates):
        return dates
    client = get_client(config_id)
    if is_error(client):
        return client
    norm_start, norm_end = dates
    return await client.create_sprint(
        CreateSprintParams(
            board_id=board_id,
            name=name,
            start_date=norm_start,
            end_date=norm_end,
            goal=goal,
        )
    )


async def update_sprint(
    sprint_id: int,
    name: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    goal: str | None = None,
    config_id: str | None = None,
) -> ToolResult:
    """Update name, dates, and/or goal of an existing sprint."""
    id_error = _validate_positive_id(sprint_id, "sprint_id")
    if id_error is not None:
        return id_error
    if name is None and start_date is None and end_date is None and goal is None:
        return error_response(VALIDATION_ERROR, "No sprint fields to update")
    if name is not None:
        name = name.strip()
        if not name:
            return error_response(VALIDATION_ERROR, "Sprint name must not be empty")
    dates = _validate_sprint_dates(start_date, end_date)
    if is_error(dates):
        return dates
    client = get_client(config_id)
    if is_error(client):
        return client
    norm_start, norm_end = dates
    return await client.update_sprint(
        sprint_id,
        UpdateSprintParams(
            name=name, start_date=norm_start, end_date=norm_end, goal=goal
        ),
    )


async def start_sprint(
    sprint_id: int,
    start_date: str | None = None,
    end_date: str | None = None,
    goal: str | None = None,
    config_id: str | None = None,
) -> ToolResult:
    """Start a future sprint, optionally setting dates and goal."""
    id_error = _validate_positive_id(sprint_id, "sprint_id")
    if id_error is not None:
        return id_error
    dates = _validate_sprint_dates(start_date, end_date)
    if is_error(dates):
        return dates
    client = get_client(config_id)
    if is_error(client):
        return client
    norm_start, norm_end = dates
    return await client.start_sprint(
        sprint_id, start_date=norm_start, end_date=norm_end, goal=goal
    )


async def close_sprint(sprint_id: int, config_id: str | None = None) -> ToolResult:
    """Close an active sprint. Jira moves incomplete issues to the backlog."""
    id_error = _validate_positive_id(sprint_id, "sprint_id")
    if id_error is not None:
        return id_error
    client = get_client(config_id)
    if is_error(client):
        return client
    return await client.close_sprint(sprint_id)


async def move_issues_to_sprint(
    sprint_id: int, issue_keys: list[str], config_id: str | None = None
) -> ToolResult:
    """Move issues into a sprint and return the moved keys."""
    id_error = _validate_positive_id(sprint_id, "sprint_id")
    if id_error is not None:
        return id_error
    keys = _normalize_issue_keys(issue_keys)
    if is_error(keys):
        return keys
    client = get_client(config_id)
    if is_error(client):
        return client
    return await client.move_issues_to_sprint(sprint_id, keys)


async def move_issues_to_backlog(
    issue_keys: list[str], config_id: str | None = None
) -> ToolResult:
    """Move issues back to the backlog and return the moved keys."""
    keys = _normalize_issue_keys(issue_keys)
    if is_error(keys):
        return keys
    client = get_client(config_id)
    if is_error(client):
        return client
    return await client.move_issues_to_backlog(keys)
