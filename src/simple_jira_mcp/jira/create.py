"""Jira create issue operation implementation."""

import logging
from dataclasses import dataclass
from typing import Any

import httpx

from simple_jira_mcp.jira.adf import text_to_adf
from simple_jira_mcp.jira.base import (
    HTTP_BAD_REQUEST,
    HTTP_CREATED,
    HTTP_NOT_FOUND,
    HTTP_OK,
    HTTP_TOO_MANY_REQUESTS,
    HTTP_UNAUTHORIZED,
    ISSUE_PATH,
    JiraClientBase,
    object_list,
)
from simple_jira_mcp.utils.errors import (
    AUTH_FAILED,
    INVALID_ISSUE_TYPE,
    INVALID_PRIORITY,
    JIRA_ERROR,
    PROJECT_NOT_FOUND,
    RATE_LIMITED,
    VALIDATION_ERROR,
    ErrorResponse,
    error_response,
    is_error,
)

logger = logging.getLogger(__name__)


@dataclass
class CreateIssueParams:
    """Parameters for creating a Jira issue."""

    project_key: str
    summary: str
    issue_type: str = "Task"
    description: str | None = None
    priority: str | None = None
    labels: list[str] | None = None
    assignee_account_id: str | None = None


class CreateOperation(JiraClientBase):
    """Handles Jira create issue operations."""

    async def create_issue(
        self, params: CreateIssueParams
    ) -> dict[str, Any] | ErrorResponse:
        """Create a new issue.

        Args:
            params: Issue creation parameters.

        Returns:
            Created issue info or error response.
        """
        url = f"{self.base_url}{ISSUE_PATH}"

        fields: dict[str, Any] = {
            "project": {"key": params.project_key},
            "summary": params.summary,
            "issuetype": {"name": params.issue_type},
        }

        if params.description:
            fields["description"] = text_to_adf(params.description)

        if params.priority:
            fields["priority"] = {"name": params.priority}

        if params.labels:
            fields["labels"] = params.labels

        if params.assignee_account_id:
            fields["assignee"] = {"accountId": params.assignee_account_id}

        payload = {"fields": fields}

        try:
            response = await self._http.post(url, json=payload)
        except httpx.RequestError as e:
            logger.exception("Request failed for create_issue")
            return error_response(JIRA_ERROR, f"Request failed: {e}")
        result = self._handle_response(response)
        rejected = is_error(result) and result["error"]["code"] == INVALID_PRIORITY
        if params.priority and rejected:
            _, other = self._error_details(response, exclude="priority")
            return await self._invalid_priority(params, other)
        return result

    async def _invalid_priority(
        self, params: CreateIssueParams, other: str | None = None
    ) -> ErrorResponse:
        """Name the rejected priority and list the ones the issue type accepts."""
        message = (
            f"Priority '{params.priority}' is not valid for {params.issue_type} "
            f"issues in {params.project_key}."
        )
        return self._priority_error(
            message, await self._allowed_priorities(params), other=other
        )

    async def _allowed_priorities(
        self, params: CreateIssueParams
    ) -> list[dict[str, Any]]:
        """Read allowed priorities from create metadata, or [] when unavailable."""
        url = f"{self.base_url}{ISSUE_PATH}/createmeta/{params.project_key}/issuetypes"
        page = {"maxResults": "200"}
        types = await self._request("GET", url, params=page)
        if is_error(types):
            return []
        wanted = params.issue_type.casefold()
        for issue_type in object_list(types.get("issueTypes")):
            if (
                issue_type.get("id") is not None
                and str(issue_type.get("name", "")).casefold() == wanted
            ):
                break
        else:
            return []
        meta = await self._request("GET", f"{url}/{issue_type.get('id')}", params=page)
        if is_error(meta):
            return []
        for field in object_list(meta.get("fields")):
            if field.get("fieldId") == "priority":
                return object_list(field.get("allowedValues"))
        return []

    def _handle_response(
        self, response: httpx.Response
    ) -> dict[str, Any] | ErrorResponse:
        """Handle create_issue response."""
        status_error = self._get_status_error(response.status_code)
        if status_error:
            return status_error

        if response.status_code == HTTP_BAD_REQUEST:
            return self._handle_bad_request(response)

        if response.status_code not in (HTTP_OK, HTTP_CREATED):
            return self._request_error(response)

        data = self._json_object(response)
        if is_error(data):
            return data
        key = data.get("key")
        url = self._browse_url(key)
        if url is None:
            return error_response(JIRA_ERROR, "Invalid JSON response from Jira API")
        return {"key": key, "id": data.get("id"), "url": url}

    def _get_status_error(self, status_code: int) -> ErrorResponse | None:
        """Return error response for known error status codes, or None."""
        status_errors = {
            HTTP_UNAUTHORIZED: (AUTH_FAILED, "Invalid credentials"),
            HTTP_NOT_FOUND: (PROJECT_NOT_FOUND, "Project not found"),
            HTTP_TOO_MANY_REQUESTS: (RATE_LIMITED, "Too many requests to Jira API"),
        }
        if status_code in status_errors:
            code, msg = status_errors[status_code]
            return error_response(code, msg)
        return None

    def _handle_bad_request(self, response: httpx.Response) -> ErrorResponse:
        """Map a 400 to an issue type, priority, or validation error.

        For issue type and priority errors, the other field errors are appended.
        """
        errors, detail = self._error_details(response)
        for field, code in (
            ("issuetype", INVALID_ISSUE_TYPE),
            ("priority", INVALID_PRIORITY),
        ):
            if field in errors:
                message = str(errors[field])
                _, other = self._error_details(response, exclude=field)
                if other:
                    message = message.rstrip(".")
                    message += f". Other errors: {other.rstrip('.')}."
                return error_response(code, message)
        if detail:
            return error_response(VALIDATION_ERROR, detail)
        return error_response(JIRA_ERROR, "Jira API error: 400")
