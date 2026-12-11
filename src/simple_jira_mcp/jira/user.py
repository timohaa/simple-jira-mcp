"""Jira user lookup operations."""

from typing import Any

from simple_jira_mcp.jira.base import MYSELF_PATH, USER_PATH, JiraClientBase
from simple_jira_mcp.utils.errors import (
    ISSUE_NOT_FOUND,
    JIRA_ERROR,
    PROJECT_NOT_FOUND,
    ErrorResponse,
    is_error,
)


class UserOperation(JiraClientBase):
    """Handle current user and assignable user lookups."""

    async def get_current_user(self) -> dict[str, Any] | ErrorResponse:
        """Fetch the authenticated Jira user's account details."""
        data = await self._request(
            "GET",
            f"{self.base_url}{MYSELF_PATH}",
            not_found=(JIRA_ERROR, "Current user not found"),
        )
        if is_error(data):
            return data
        return self._format_user(data)

    async def search_assignable_users(
        self,
        *,
        project_key: str | None,
        issue_key: str | None,
        query: str | None,
        max_results: int,
    ) -> dict[str, Any] | ErrorResponse:
        """Find users assignable to an issue or project."""
        params: dict[str, str] = {"maxResults": str(max_results)}
        if issue_key is not None:
            params["issueKey"] = issue_key
            not_found = (ISSUE_NOT_FOUND, "Issue not found")
        else:
            params["project"] = str(project_key)
            not_found = (PROJECT_NOT_FOUND, "Project not found")
        if query is not None:
            params["query"] = query

        data = await self._request_list(
            "GET",
            f"{self.base_url}{USER_PATH}/assignable/search",
            params=params,
            not_found=not_found,
        )
        if is_error(data):
            return data
        return {"users": [self._format_user(user) for user in data]}

    @staticmethod
    def _format_user(data: dict[str, Any]) -> dict[str, Any]:
        """Extract compact user metadata from a Jira user object."""
        account_id = data.get("accountId")
        display_name = data.get("displayName")
        active = data.get("active")
        account_type = data.get("accountType")
        return {
            "account_id": account_id if isinstance(account_id, str) else None,
            "display_name": display_name if isinstance(display_name, str) else None,
            "active": active if isinstance(active, bool) else None,
            "account_type": account_type if isinstance(account_type, str) else None,
        }
