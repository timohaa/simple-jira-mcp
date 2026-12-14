"""Jira API client for REST API v3.

Call Jira operations through JiraClient. Each module implements an operation group:

- base.py: Common utilities and constants
- search.py: Search operations
- issue.py: Get issue operations
- create.py: Create issue operations
- attachment.py: Attachment download operations
- workflow.py: Issue transitions and comments
- edit.py: Issue updates, assignment, and deletion
- user.py: Current user and assignable user lookups
- agile.py: Board, sprint lifecycle, and backlog operations (Agile REST API)
"""

from pathlib import Path
from typing import Any

from simple_jira_mcp.config import JiraConfig, get_config
from simple_jira_mcp.jira.agile import (
    AgileOperation,
    CreateSprintParams,
    UpdateSprintParams,
)
from simple_jira_mcp.jira.attachment import AttachmentOperation
from simple_jira_mcp.jira.base import HttpSession
from simple_jira_mcp.jira.create import CreateIssueParams, CreateOperation
from simple_jira_mcp.jira.edit import EditOperation, UpdateIssueParams
from simple_jira_mcp.jira.issue import IssueOperation
from simple_jira_mcp.jira.search import (
    DEFAULT_SEARCH_FIELDS,
    SearchOperation,
    SearchParams,
)
from simple_jira_mcp.jira.user import UserOperation
from simple_jira_mcp.jira.workflow import WorkflowOperation
from simple_jira_mcp.utils.errors import (
    CONFIG_NOT_FOUND,
    ErrorResponse,
    error_response,
)

# Public names of this module, including the parameter dataclasses
# re-exported from the jira submodules.
__all__ = [
    "CreateIssueParams",
    "CreateSprintParams",
    "JiraClient",
    "SearchParams",
    "UpdateIssueParams",
    "UpdateSprintParams",
    "close_clients",
    "get_client",
]


class JiraClient:
    """Async client for Jira Cloud REST API v3 and Agile REST API v1.0."""

    def __init__(self, config: JiraConfig) -> None:
        """Initialize the Jira client with a shared HTTP session."""
        self.config = config
        self._session = HttpSession(config)
        self._search = SearchOperation(config, self._session)
        self._issue = IssueOperation(config, self._session)
        self._create = CreateOperation(config, self._session)
        self._attachment = AttachmentOperation(config, self._session)
        self._workflow = WorkflowOperation(config, self._session)
        self._edit = EditOperation(config, self._session)
        self._user = UserOperation(config, self._session)
        self._agile = AgileOperation(config, self._session)

    async def aclose(self) -> None:
        """Close the pooled HTTP connections."""
        await self._session.aclose()

    async def search(
        self,
        jql: str,
        *,
        max_results: int = 50,
        next_page_token: str | None = None,
        fields: list[str] | None = None,
    ) -> dict[str, Any] | ErrorResponse:
        """Search for issues using JQL."""
        params = SearchParams(
            jql=jql,
            max_results=max_results,
            next_page_token=next_page_token,
            fields=fields if fields is not None else DEFAULT_SEARCH_FIELDS.copy(),
        )
        return await self._search.search(params)

    async def get_issue(
        self,
        issue_key: str,
        *,
        include_comments: bool = True,
        include_attachments: bool = True,
    ) -> dict[str, Any] | ErrorResponse:
        """Get detailed information for a single issue."""
        return await self._issue.get_issue(
            issue_key,
            include_comments=include_comments,
            include_attachments=include_attachments,
        )

    async def create_issue(
        self,
        params: CreateIssueParams,
    ) -> dict[str, Any] | ErrorResponse:
        """Create a new issue."""
        return await self._create.create_issue(params)

    async def get_transitions(self, issue_key: str) -> dict[str, Any] | ErrorResponse:
        """Get available transitions and their screen fields for an issue."""
        return await self._workflow.get_transitions(issue_key)

    async def transition_issue(
        self,
        issue_key: str,
        transition: str,
        *,
        comment: str | None = None,
        resolution: str | None = None,
        fields: dict[str, Any] | None = None,
    ) -> dict[str, Any] | ErrorResponse:
        """Transition an issue by ID or name and return the resulting state."""
        return await self._workflow.transition_issue(
            issue_key, transition, comment=comment, resolution=resolution, fields=fields
        )

    async def add_comment(
        self, issue_key: str, body: str
    ) -> dict[str, Any] | ErrorResponse:
        """Add a plain-text comment to an issue."""
        return await self._workflow.add_comment(issue_key, body)

    async def update_issue(
        self, issue_key: str, params: UpdateIssueParams
    ) -> dict[str, Any] | ErrorResponse:
        """Update fields on an issue."""
        return await self._edit.update_issue(issue_key, params)

    async def assign_issue(
        self, issue_key: str, account_id: str | None
    ) -> dict[str, Any] | ErrorResponse:
        """Assign an issue to an account ID, or unassign when None."""
        return await self._edit.assign_issue(issue_key, account_id)

    async def delete_issue(
        self, issue_key: str, *, delete_subtasks: bool = False
    ) -> dict[str, Any] | ErrorResponse:
        """Permanently delete an issue."""
        return await self._edit.delete_issue(issue_key, delete_subtasks=delete_subtasks)

    async def get_current_user(self) -> dict[str, Any] | ErrorResponse:
        """Return the authenticated Jira user."""
        return await self._user.get_current_user()

    async def search_assignable_users(
        self,
        *,
        project_key: str | None,
        issue_key: str | None,
        query: str | None,
        max_results: int = 50,
    ) -> dict[str, Any] | ErrorResponse:
        """Search users assignable to an issue or project."""
        return await self._user.search_assignable_users(
            project_key=project_key,
            issue_key=issue_key,
            query=query,
            max_results=max_results,
        )

    async def list_boards(
        self,
        *,
        project_key: str | None,
        board_type: str | None,
    ) -> dict[str, Any] | ErrorResponse:
        """List Agile boards, optionally filtered by project or type."""
        return await self._agile.list_boards(
            project_key=project_key, board_type=board_type
        )

    async def list_sprints(
        self,
        *,
        project_key: str | None,
        board_id: int | None,
        states: list[str],
    ) -> dict[str, Any] | ErrorResponse:
        """List sprints of a board, or of every board in a project."""
        return await self._agile.list_sprints(
            project_key=project_key, board_id=board_id, states=states
        )

    async def create_sprint(
        self, params: CreateSprintParams
    ) -> dict[str, Any] | ErrorResponse:
        """Create a future sprint on a board."""
        return await self._agile.create_sprint(params)

    async def update_sprint(
        self, sprint_id: int, params: UpdateSprintParams
    ) -> dict[str, Any] | ErrorResponse:
        """Partially update a sprint."""
        return await self._agile.update_sprint(sprint_id, params)

    async def start_sprint(
        self,
        sprint_id: int,
        *,
        start_date: str | None = None,
        end_date: str | None = None,
        goal: str | None = None,
    ) -> dict[str, Any] | ErrorResponse:
        """Start a future sprint by transitioning its state to active."""
        params = UpdateSprintParams(
            start_date=start_date, end_date=end_date, goal=goal, state="active"
        )
        return await self._agile.update_sprint(sprint_id, params)

    async def close_sprint(self, sprint_id: int) -> dict[str, Any] | ErrorResponse:
        """Close an active sprint by transitioning its state to closed."""
        return await self._agile.update_sprint(
            sprint_id, UpdateSprintParams(state="closed")
        )

    async def move_issues_to_sprint(
        self, sprint_id: int, issue_keys: list[str]
    ) -> dict[str, Any] | ErrorResponse:
        """Move issues into a sprint."""
        return await self._agile.move_issues_to_sprint(sprint_id, issue_keys)

    async def move_issues_to_backlog(
        self, issue_keys: list[str]
    ) -> dict[str, Any] | ErrorResponse:
        """Move issues back to the backlog."""
        return await self._agile.move_issues_to_backlog(issue_keys)

    async def download_attachment(
        self,
        attachment_id: str,
        output_dir: Path,
        issue_key: str,
        filename: str,
    ) -> dict[str, Any] | ErrorResponse:
        """Download an attachment to a local file."""
        return await self._attachment.download_attachment(
            attachment_id,
            output_dir,
            issue_key,
            filename,
        )


_clients: dict[str, JiraClient] = {}
# Clients replaced by a config reload, kept until close_clients closes them.
_retired: list[JiraClient] = []


def get_client(config_id: str | None = None) -> JiraClient | ErrorResponse:
    """Return the pooled client for a configuration, or CONFIG_NOT_FOUND."""
    config = get_config(config_id)
    if not config:
        message = (
            f"Configuration '{config_id}' not found"
            if config_id is not None
            else "No configuration available"
        )
        return error_response(CONFIG_NOT_FOUND, message)

    client = _clients.get(config.id)
    # Reloading the configuration replaces the JiraConfig objects, which
    # invalidates clients built from the old ones.
    if client is None or client.config is not config:
        if client is not None:
            _retired.append(client)
        client = JiraClient(config)
        _clients[config.id] = client
    return client


async def close_clients() -> None:
    """Close every pooled and retired client. Called on server shutdown."""
    while _clients:
        _, client = _clients.popitem()
        await client.aclose()
    while _retired:
        await _retired.pop().aclose()
