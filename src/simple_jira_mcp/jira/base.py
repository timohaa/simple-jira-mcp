"""Base Jira client with shared utilities and constants."""

import logging
from typing import Any

import httpx

from simple_jira_mcp.config import JiraConfig
from simple_jira_mcp.jira.adf import adf_to_text
from simple_jira_mcp.utils.errors import (
    AUTH_FAILED,
    INVALID_PRIORITY,
    ISSUE_NOT_FOUND,
    JIRA_ERROR,
    RATE_LIMITED,
    VALIDATION_ERROR,
    ErrorResponse,
    error_response,
)

logger = logging.getLogger(__name__)

HTTP_OK = 200
HTTP_CREATED = 201
HTTP_NO_CONTENT = 204
HTTP_BAD_REQUEST = 400
HTTP_UNAUTHORIZED = 401
HTTP_NOT_FOUND = 404
HTTP_TOO_MANY_REQUESTS = 429

API_BASE = "/rest/api/3"
AGILE_BASE = "/rest/agile/1.0"
SEARCH_PATH = f"{API_BASE}/search/jql"
ISSUE_PATH = f"{API_BASE}/issue"
ATTACHMENT_PATH = f"{API_BASE}/attachment/content"


def as_object(value: object) -> dict[str, Any]:
    """Read optional Jira metadata as an object, defaulting to empty."""
    return value if isinstance(value, dict) else {}


def object_list(value: object) -> list[dict[str, Any]]:
    """Read the object entries in an optional Jira array."""
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def jira_id(value: object) -> str | None:
    """Return a Jira string or numeric ID in its public string form."""
    return str(value) if type(value) in (str, int) else None


def string_list(value: object) -> list[str]:
    """Read the string entries in an optional Jira array."""
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


class HttpSession:
    """One pooled, authenticated HTTP client for a Jira instance.

    Create the client on first use to bind it to the requesting event loop.
    """

    def __init__(self, config: JiraConfig) -> None:
        """Initialize the session.

        Args:
            config: Jira configuration with credentials and timeout.
        """
        self._config = config
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        """Return the shared client, creating it on first use."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                auth=(self._config.email, self._config.token),
                timeout=self._config.timeout,
            )
        return self._client

    async def aclose(self) -> None:
        """Close the client if one was created."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None


class JiraClientBase:
    """Base class for Jira API operations with shared utilities."""

    def __init__(self, config: JiraConfig, session: HttpSession | None = None) -> None:
        """Initialize the Jira client base.

        Args:
            config: Jira configuration with URL and credentials.
            session: HTTP session to share with other operations. A private
                one is created when omitted.
        """
        self.config = config
        self.base_url = config.url
        self._session = session or HttpSession(config)

    @property
    def _http(self) -> httpx.AsyncClient:
        """The session's HTTP client."""
        return self._session.client

    async def _request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, str] | None = None,
        payload: dict[str, Any] | None = None,
        success_status: int = HTTP_OK,
        classify_priority: bool = False,
        not_found: tuple[str, str] = (ISSUE_NOT_FOUND, "Issue not found"),
    ) -> dict[str, Any] | ErrorResponse:
        """Send a request and map the response to a result or error.

        Args:
            method: HTTP method.
            url: Absolute request URL.
            params: Query parameters.
            payload: JSON body.
            success_status: Status code that signals success.
            classify_priority: Identify a named priority rejected by Jira.
            not_found: Error code and message returned for a 404 response.
        """
        try:
            response = await self._http.request(
                method, url, params=params, json=payload
            )
        except httpx.RequestError as e:
            logger.exception("Request failed for %s %s", method, url)
            return error_response(JIRA_ERROR, f"Request failed: {e}")

        status_errors = {
            HTTP_UNAUTHORIZED: (AUTH_FAILED, "Invalid credentials"),
            HTTP_NOT_FOUND: not_found,
            HTTP_TOO_MANY_REQUESTS: (RATE_LIMITED, "Too many requests to Jira API"),
        }
        if response.status_code in status_errors:
            code, message = status_errors[response.status_code]
            return error_response(code, message)
        if response.status_code == success_status:
            if success_status == HTTP_NO_CONTENT:
                return {}
            return self._json_object(response)

        return self._request_error(response, classify_priority)

    @staticmethod
    def _request_error(
        response: httpx.Response, classify_priority: bool
    ) -> ErrorResponse:
        """Map field errors before flattening Jira's details into a message."""
        code = (
            VALIDATION_ERROR if response.status_code == HTTP_BAD_REQUEST else JIRA_ERROR
        )
        errors, detail = JiraClientBase._error_details(response)
        if classify_priority and code == VALIDATION_ERROR and "priority" in errors:
            code = INVALID_PRIORITY
        return error_response(code, detail or f"Jira API error: {response.status_code}")

    @staticmethod
    def _error_details(response: httpx.Response) -> tuple[dict[str, Any], str | None]:
        """Read Jira's field errors and its error details as one message."""
        try:
            data = as_object(response.json())
        except ValueError:
            return {}, None
        errors = as_object(data.get("errors"))
        messages = data.get("errorMessages")
        if errors:
            return errors, ", ".join(f"{key}: {value}" for key, value in errors.items())
        if isinstance(messages, str) and messages:
            return errors, messages
        if isinstance(messages, list) and messages:
            return errors, str(messages[0])
        return errors, None

    @staticmethod
    def _json_object(response: httpx.Response) -> dict[str, Any] | ErrorResponse:
        """Decode a success response body, which must be a JSON object."""
        try:
            data = response.json()
        except ValueError:
            data = None
        if isinstance(data, dict):
            return data
        return error_response(JIRA_ERROR, "Invalid JSON response from Jira API")

    @classmethod
    def _priority_error(
        cls, message: str, allowed: list[dict[str, Any]]
    ) -> ErrorResponse:
        """Build INVALID_PRIORITY, appending the allowed names when known."""
        names = [name for item in allowed if (name := cls._extract_name(item))]
        if names:
            message += f" Valid priorities: {', '.join(names)}."
        return error_response(INVALID_PRIORITY, message)

    @staticmethod
    def _extract_name(obj: dict[str, Any] | None) -> str | None:
        """Extract 'name' field from a Jira object."""
        name = as_object(obj).get("name")
        return name if isinstance(name, str) else None

    @staticmethod
    def _extract_display_name(obj: dict[str, Any] | None) -> str | None:
        """Extract 'displayName' field from a Jira user object."""
        if obj and isinstance(obj, dict):
            return obj.get("displayName")
        return None

    @staticmethod
    def _extract_key(obj: dict[str, Any] | None) -> str | None:
        """Extract 'key' field from a Jira object."""
        if obj and isinstance(obj, dict):
            return obj.get("key")
        return None

    def _browse_url(self, key: object) -> str | None:
        """Link to an issue in the Jira UI, or None without a usable key."""
        return f"{self.base_url}/browse/{key}" if isinstance(key, str) and key else None

    def _extract_comments(self, comment_data: object) -> list[dict[str, Any]]:
        """Extract comments from issue data."""
        comments = []
        for comment in object_list(as_object(comment_data).get("comments")):
            comments.append(
                {
                    "author": self._extract_display_name(comment.get("author")),
                    "created": comment.get("created"),
                    "body": adf_to_text(comment.get("body")),
                }
            )
        return comments

    def _extract_attachments(self, attachment_data: object) -> list[dict[str, Any]]:
        """Extract attachment metadata from issue data."""
        attachments = []
        for att in object_list(attachment_data):
            size_bytes = att.get("size")
            if not isinstance(size_bytes, (int, float)):
                size_bytes = 0
            filename = att.get("filename")
            attachments.append(
                {
                    "id": jira_id(att.get("id")),
                    "filename": filename if isinstance(filename, str) else None,
                    "size_kb": round(size_bytes / 1024, 2),
                    "mime_type": att.get("mimeType"),
                    "created": att.get("created"),
                }
            )
        return attachments
