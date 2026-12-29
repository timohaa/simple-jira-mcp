"""Tools for updating, assigning, and deleting issues."""

from typing import Any

from simple_jira_mcp.jira.edit import UpdateIssueParams
from simple_jira_mcp.tools.create import normalize_issue_fields
from simple_jira_mcp.tools.workflow import client_for_issue
from simple_jira_mcp.utils.errors import (
    VALIDATION_ERROR,
    ToolResult,
    error_response,
    is_error,
)


async def update_issue(
    issue_key: str,
    summary: str | None = None,
    description: str | None = None,
    priority: str | None = None,
    labels: list[str] | None = None,
    assignee_account_id: str | None = None,
    fields: dict[str, Any] | None = None,
    config_id: str | None = None,
) -> ToolResult:
    """Update fields on an issue. Omitted parameters leave their field unchanged.

    Labels replace the current set. Pass other fields in Jira REST format
    through `fields`. Use null values to clear fields.
    """
    issue_key = issue_key.strip().upper()
    client = client_for_issue(issue_key, config_id)
    if is_error(client):
        return client
    if summary is not None:
        summary = summary.strip()
        if not summary:
            return error_response(VALIDATION_ERROR, "Summary must not be empty")
    params = UpdateIssueParams(
        summary=summary,
        description=description,
        priority=priority,
        labels=labels,
        assignee_account_id=assignee_account_id,
        fields=fields,
    )
    field_error = normalize_issue_fields(params)
    if field_error is not None:
        return field_error
    return await client.update_issue(issue_key, params)


async def assign_issue(
    issue_key: str,
    assignee_account_id: str | None = None,
    config_id: str | None = None,
) -> ToolResult:
    """Assign an issue to an account ID, or unassign when omitted or null."""
    issue_key = issue_key.strip().upper()
    client = client_for_issue(issue_key, config_id)
    if is_error(client):
        return client
    if assignee_account_id is not None:
        assignee_account_id = assignee_account_id.strip()
        if not assignee_account_id:
            return error_response(
                VALIDATION_ERROR,
                "Assignee account ID must not be empty. Omit or pass null to unassign",
            )
    return await client.assign_issue(issue_key, assignee_account_id)


async def delete_issue(
    issue_key: str, delete_subtasks: bool = False, config_id: str | None = None
) -> ToolResult:
    """Permanently delete an issue. Jira cannot restore deleted issues."""
    issue_key = issue_key.strip().upper()
    client = client_for_issue(issue_key, config_id)
    if is_error(client):
        return client
    return await client.delete_issue(issue_key, delete_subtasks=delete_subtasks)
