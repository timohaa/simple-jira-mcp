"""Input validation utilities for Jira MCP Server."""

import re
from collections.abc import Sequence
from datetime import datetime
from typing import Literal, get_args

# [0-9] and \Z, not \d and $: \d accepts any Unicode digit and $ a trailing newline.
ISSUE_KEY_PATTERN = re.compile(r"^[A-Z][A-Z0-9]+-[0-9]+\Z")
PROJECT_KEY_PATTERN = re.compile(r"^[A-Z][A-Z0-9]+\Z")
ATTACHMENT_ID_PATTERN = re.compile(r"^[0-9]+\Z")

SPRINT_STATES = frozenset({"active", "future", "closed"})

# Single source for the list_boards schema enum and runtime validation.
BoardType = Literal["scrum", "kanban", "simple"]
ALLOWED_BOARD_TYPES: frozenset[str] = frozenset(get_args(BoardType))

MAX_LIMIT = 100
MIN_LIMIT = 1
DISALLOWED_JQL_PATTERN = re.compile(r"[;\r\n]")

# Single source for the search_issues schema enum and the runtime allowlist.
SearchField = Literal[
    "summary",
    "status",
    "assignee",
    "priority",
    "updated",
    "created",
    "labels",
    "issuetype",
    "reporter",
    "resolution",
    "description",
    "comment",
    "attachment",
    "project",
]
ALLOWED_SEARCH_FIELDS: frozenset[str] = frozenset(get_args(SearchField))

BOUNDING_KEYWORDS = frozenset(
    [
        "project",
        "assignee",
        "reporter",
        "created",
        "updated",
        "resolved",
        "status",
        "type",
        "issuetype",
        "priority",
        "key",
        "id",
    ]
)


def validate_issue_key(key: str) -> bool:
    """Validate a Jira issue key format.

    Args:
        key: The issue key to validate (e.g., "ONE-123").

    Returns:
        True if valid, False otherwise.
    """
    return bool(ISSUE_KEY_PATTERN.match(key))


def validate_project_key(key: str) -> bool:
    """Validate a Jira project key format.

    Args:
        key: The project key to validate (e.g., "ONE").

    Returns:
        True if valid, False otherwise.
    """
    return bool(PROJECT_KEY_PATTERN.match(key))


def validate_attachment_id(attachment_id: str) -> bool:
    """Validate an attachment ID format.

    Args:
        attachment_id: The attachment ID to validate.

    Returns:
        True if valid (numeric string), False otherwise.
    """
    return bool(ATTACHMENT_ID_PATTERN.match(attachment_id))


def parse_sprint_states(states: str) -> list[str] | None:
    """Split a comma-separated sprint state filter.

    Args:
        states: Value such as "active,future".

    Returns:
        The lower-cased states in order without duplicates, or None when the
        value is empty or names an unknown state.
    """
    parsed = list(dict.fromkeys(s.strip().lower() for s in states.split(",")))
    if not parsed or not all(state in SPRINT_STATES for state in parsed):
        return None
    return parsed


def parse_iso_datetime(value: str) -> tuple[datetime, str] | None:
    """Parse an ISO 8601 datetime with timezone and normalize to milliseconds.

    Args:
        value: ISO 8601 datetime string with a timezone offset or Z.

    Returns:
        Tuple of (aware datetime, normalized ISO string), or None if invalid.
    """
    trimmed = value.strip()
    if not trimmed or not any(sep in trimmed for sep in ("T", "t", " ")):
        return None
    try:
        parsed = datetime.fromisoformat(trimmed)
    except ValueError:
        return None
    offset = parsed.utcoffset()
    if parsed.tzinfo is None or offset is None:
        return None
    # Jira accepts Z or +-HH:MM offsets only, not sub-minute offsets.
    if offset.microseconds != 0 or offset.seconds % 60 != 0:
        return None
    # Truncate sub-millisecond precision so datetime comparisons match the
    # millisecond strings sent to Jira.
    truncated = parsed.replace(microsecond=(parsed.microsecond // 1000) * 1000)
    formatted = truncated.isoformat(timespec="milliseconds")
    if formatted.endswith("+00:00"):
        formatted = f"{formatted[:-6]}Z"
    return truncated, formatted


def validate_limit(limit: int) -> bool:
    """Validate a pagination limit.

    Args:
        limit: The limit value to validate.

    Returns:
        True if valid (1-100 and not a boolean), False otherwise.
    """
    return not isinstance(limit, bool) and MIN_LIMIT <= limit <= MAX_LIMIT


def is_bounded_query(jql: str) -> bool:
    """Check if a JQL query has at least one bounding filter.

    Jira Cloud API v3 requires bounded queries. This function checks
    if the JQL contains at least one keyword that limits the result set.

    Args:
        jql: The JQL query string.

    Returns:
        True if the query is bounded, False otherwise.
    """
    jql_lower = jql.lower()
    # Keywords inside quoted strings or the ORDER BY clause don't bound the
    # result set, so strip both before matching.
    jql_lower = re.sub(r'"(?:\\.|[^"\\])*"' r"|'(?:\\.|[^'\\])*'", " ", jql_lower)
    jql_lower = re.sub(r"\border\s+by\b.*", " ", jql_lower, flags=re.DOTALL)
    return any(re.search(rf"\b{keyword}\b", jql_lower) for keyword in BOUNDING_KEYWORDS)


def has_disallowed_jql_chars(jql: str) -> bool:
    """Detect disallowed characters in JQL to guard against injection.

    Args:
        jql: The JQL query string.

    Returns:
        True if the query contains disallowed characters, False otherwise.
    """
    return bool(DISALLOWED_JQL_PATTERN.search(jql))


def validate_search_fields(fields: Sequence[str]) -> tuple[bool, str | None]:
    """Validate requested search fields against an allowlist.

    Args:
        fields: List of requested field names.

    Returns:
        Tuple of (is_valid, first_invalid_field), or (False, None) for no fields.
    """
    if not fields:
        return False, None
    for field in fields:
        if not field or field not in ALLOWED_SEARCH_FIELDS:
            return False, field
    return True, None


def sanitize_filename(filename: str) -> str:
    """Sanitize a filename to prevent directory traversal attacks.

    Args:
        filename: The original filename.

    Returns:
        A safe filename: directory parts dropped, reserved characters replaced
        with underscores.
    """
    # Normalize separators to handle Windows and POSIX paths alike.
    safe = filename.replace("\\", "/").split("/")[-1]
    safe = re.sub(r'[:\x00<>"|?*]', "_", safe)
    safe = safe.strip()
    # Dot-only names ("." or "..") resolve to directories, not files
    if not safe or not safe.strip("."):
        return "attachment"
    return safe
