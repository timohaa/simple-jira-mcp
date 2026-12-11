"""Current user and assignable user lookup tool implementations."""

from simple_jira_mcp.jira.client import get_client
from simple_jira_mcp.utils.errors import (
    VALIDATION_ERROR,
    ErrorResponse,
    ToolResult,
    error_response,
    is_error,
)
from simple_jira_mcp.utils.validation import (
    MAX_LIMIT,
    MIN_LIMIT,
    validate_issue_key,
    validate_limit,
    validate_project_key,
)


def _normalize_scope(
    project_key: str | None, issue_key: str | None
) -> tuple[str | None, str | None] | ErrorResponse:
    """Validate and normalize the issue_key or project_key selector."""
    if issue_key is not None:
        key = issue_key.strip().upper()
        if not key or not validate_issue_key(key):
            return error_response(
                VALIDATION_ERROR,
                f"Invalid issue key format: '{key}'. Expected format: PROJECT-123",
            )
        return None, key
    if not (project_key and project_key.strip()):
        return error_response(
            VALIDATION_ERROR, "Either project_key or issue_key is required"
        )
    key = project_key.strip().upper()
    if not validate_project_key(key):
        return error_response(
            VALIDATION_ERROR,
            f"Invalid project key format: '{key}'. Expected format: PROJECT",
        )
    return key, None


async def get_current_user(config_id: str | None = None) -> ToolResult:
    """Return the authenticated Jira user's account ID and display name."""
    client = get_client(config_id)
    if is_error(client):
        return client
    return await client.get_current_user()


async def search_assignable_users(
    project_key: str | None = None,
    issue_key: str | None = None,
    query: str | None = None,
    limit: int = 50,
    config_id: str | None = None,
) -> ToolResult:
    """Find users assignable to an issue or project."""
    scope = _normalize_scope(project_key, issue_key)
    if is_error(scope):
        return scope
    if not validate_limit(limit):
        return error_response(
            VALIDATION_ERROR, f"Limit must be between {MIN_LIMIT} and {MAX_LIMIT}"
        )
    if query is not None:
        query = query.strip()
        if not query:
            return error_response(
                VALIDATION_ERROR,
                "Query must not be empty; omit it to list all assignable users",
            )
    client = get_client(config_id)
    if is_error(client):
        return client
    resolved_project, resolved_issue = scope
    return await client.search_assignable_users(
        project_key=resolved_project,
        issue_key=resolved_issue,
        query=query,
        max_results=limit,
    )
