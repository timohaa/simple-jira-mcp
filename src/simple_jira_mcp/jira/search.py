"""Jira search operation implementation."""

import logging
from dataclasses import dataclass, field
from typing import Any

import httpx

from simple_jira_mcp.jira.adf import adf_to_text
from simple_jira_mcp.jira.base import (
    HTTP_BAD_REQUEST,
    HTTP_OK,
    HTTP_TOO_MANY_REQUESTS,
    HTTP_UNAUTHORIZED,
    SEARCH_PATH,
    JiraClientBase,
    as_object,
    object_list,
)
from simple_jira_mcp.utils.errors import (
    AUTH_FAILED,
    INVALID_JQL,
    JIRA_ERROR,
    RATE_LIMITED,
    ErrorResponse,
    error_response,
    is_error,
)

logger = logging.getLogger(__name__)

DEFAULT_SEARCH_FIELDS = [
    "summary",
    "status",
    "assignee",
    "priority",
    "updated",
    "created",
    "labels",
    "issuetype",
]


@dataclass
class SearchParams:
    """Parameters for Jira issue search."""

    jql: str
    max_results: int = 50
    next_page_token: str | None = None
    fields: list[str] = field(default_factory=DEFAULT_SEARCH_FIELDS.copy)


class SearchOperation(JiraClientBase):
    """Handles Jira search operations."""

    async def search(self, params: SearchParams) -> dict[str, Any] | ErrorResponse:
        """Search for issues using JQL.

        Args:
            params: Search parameters.

        Returns:
            Search results or error response.
        """
        logger.info("Executing JQL search (config_id=%s)", self.config.id)
        # Query text can hold customer names or other private data.
        logger.debug("JQL: %s", params.jql)

        url = f"{self.base_url}{SEARCH_PATH}"
        payload: dict[str, Any] = {
            "jql": params.jql,
            "maxResults": params.max_results,
            "fields": params.fields,
        }

        # Use cursor-based pagination (nextPageToken) instead of startAt
        if params.next_page_token:
            payload["nextPageToken"] = params.next_page_token

        try:
            response = await self._http.post(url, json=payload)
        except httpx.RequestError as e:
            logger.exception("Request failed for JQL search")
            return error_response(JIRA_ERROR, f"Request failed: {e}")
        return self._handle_response(response, params.fields)

    def _handle_response(
        self, response: httpx.Response, requested_fields: list[str]
    ) -> dict[str, Any] | ErrorResponse:
        """Convert a search response to tool results or an error."""
        if response.status_code == HTTP_UNAUTHORIZED:
            return error_response(AUTH_FAILED, "Invalid credentials")
        if response.status_code == HTTP_TOO_MANY_REQUESTS:
            return error_response(RATE_LIMITED, "Too many requests to Jira API")
        if response.status_code == HTTP_BAD_REQUEST:
            try:
                data = response.json()
                messages = data.get("errorMessages", [])
                msg = messages[0] if messages else "Invalid JQL query"
            except Exception:
                msg = "Invalid JQL query"
            return error_response(INVALID_JQL, msg)

        if response.status_code != HTTP_OK:
            return error_response(JIRA_ERROR, f"Jira API error: {response.status_code}")

        data = self._json_object(response)
        if is_error(data):
            return data
        return self._transform_results(data, requested_fields)

    def _transform_results(
        self, data: dict[str, Any], requested_fields: list[str]
    ) -> dict[str, Any]:
        """Convert Jira search results to the tool response format.

        The /search/jql endpoint has no total count; pagination state comes
        from isLast and nextPageToken only.
        """
        issues = [
            self._transform_issue(issue, requested_fields)
            for issue in object_list(data.get("issues"))
        ]

        next_token = data.get("nextPageToken")

        # Use the token when isLast is absent so clients can fetch remaining pages.
        result: dict[str, Any] = {
            "issues": issues,
            "is_last": data.get("isLast", next_token is None),
        }

        if next_token:
            result["next_page_token"] = next_token

        return result

    def _transform_issue(
        self, issue: dict[str, Any], requested_fields: list[str]
    ) -> dict[str, Any]:
        """Transform one raw issue, emitting only the requested fields."""
        fields = as_object(issue.get("fields"))
        extractors: dict[str, tuple[str, Any]] = {
            "summary": ("summary", fields.get("summary")),
            "status": ("status", self._extract_name(fields.get("status"))),
            "assignee": (
                "assignee",
                self._extract_display_name(fields.get("assignee")),
            ),
            "reporter": (
                "reporter",
                self._extract_display_name(fields.get("reporter")),
            ),
            "priority": ("priority", self._extract_name(fields.get("priority"))),
            "resolution": ("resolution", self._extract_name(fields.get("resolution"))),
            "issuetype": ("issue_type", self._extract_name(fields.get("issuetype"))),
            "labels": ("labels", fields.get("labels", [])),
            "created": ("created", fields.get("created")),
            "updated": ("updated", fields.get("updated")),
            "description": ("description", adf_to_text(fields.get("description"))),
            "comment": ("comments", self._extract_comments(fields.get("comment"))),
            "attachment": (
                "attachments",
                self._extract_attachments(fields.get("attachment")),
            ),
            "project": ("project", self._extract_key(fields.get("project"))),
        }

        result: dict[str, Any] = {"key": issue.get("key")}
        for name in requested_fields:
            if name in extractors:
                output_key, value = extractors[name]
                result[output_key] = value
        key = result["key"]
        result["url"] = (
            f"{self.base_url}/browse/{key}" if isinstance(key, str) and key else None
        )
        return result
