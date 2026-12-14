"""Tests for how JiraClient.create_issue reports an invalid priority."""

from dataclasses import replace

import httpx
import pytest

from simple_jira_mcp.jira.create import CreateIssueParams

PARAMS = CreateIssueParams(project_key="ONE", summary="Summary")


TYPES_URL = (
    "https://example.atlassian.net/rest/api/3/issue/createmeta/ONE/issuetypes"
    "?maxResults=200"
)
TYPE_FIELDS_URL = (
    "https://example.atlassian.net/rest/api/3/issue/createmeta/ONE/issuetypes/10010"
    "?maxResults=200"
)


INVALID = "Priority 'NoSuchPriority' is not valid for Task issues in ONE."


@pytest.mark.parametrize(
    "faults,lookups,message",
    [
        (
            {},
            [TYPES_URL, TYPE_FIELDS_URL],
            f"{INVALID} Valid priorities: Highest, High, Medium, Low, Lowest.",
        ),
        (
            {
                1: httpx.Response(
                    200, json={"issueTypes": [{"name": "Task", "id": None}]}
                )
            },
            [TYPES_URL],
            INVALID,
        ),
        ({1: httpx.Response(200, json={"issueTypes": None})}, [TYPES_URL], INVALID),
        (
            {2: httpx.Response(200, json={"fields": None})},
            [TYPES_URL, TYPE_FIELDS_URL],
            INVALID,
        ),
        (
            {
                2: httpx.Response(
                    200,
                    json={"fields": [{"fieldId": "priority", "allowedValues": None}]},
                )
            },
            [TYPES_URL, TYPE_FIELDS_URL],
            INVALID,
        ),
        ({2: httpx.Response(500)}, [TYPES_URL, TYPE_FIELDS_URL], INVALID),
        ({1: httpx.Response(403)}, [TYPES_URL], INVALID),
    ],
    ids=[
        "recorded",
        "type-without-id",
        "null-issue-types",
        "null-fields",
        "null-allowed-values",
        "fields-lookup-500",
        "types-lookup-403",
    ],
)
async def test_create_issue_unknown_priority_lists_valid_priorities(
    client, replay, faults, lookups, message
):
    """Test create_issue names the priority and lists the allowed ones."""
    jira = replay("create_invalid_priority", faults)

    result = await client.create_issue(replace(PARAMS, priority="NoSuchPriority"))

    assert [str(request.url) for request in jira.requests[1:]] == lookups
    assert result["error"] == {"code": "INVALID_PRIORITY", "message": message}


async def test_create_issue_unknown_priority_for_type_without_priority(client, replay):
    """The sandbox Bug type has no priority field, so none can be listed."""
    jira = replay("create_invalid_priority_type_without_priority")

    result = await client.create_issue(
        replace(PARAMS, issue_type="Bug", priority="NoSuchPriority")
    )

    assert len(jira.requests) == 3
    assert result["error"] == {
        "code": "INVALID_PRIORITY",
        "message": "Priority 'NoSuchPriority' is not valid for Bug issues in ONE.",
    }


async def test_create_issue_priority_error_without_priority(client, replay):
    """Test create_issue keeps Jira's message when no priority was sent."""
    fault = httpx.Response(400, json={"errors": {"priority": "Priority is required"}})
    jira = replay("create_invalid_priority", {0: fault})

    result = await client.create_issue(PARAMS)

    assert len(jira.requests) == 1
    assert result["error"] == {
        "code": "INVALID_PRIORITY",
        "message": "Priority is required",
    }


async def test_create_issue_priority_error_preserves_other_field_errors(client, replay):
    """Sibling field errors are kept alongside the priority suggestion."""
    fault = httpx.Response(
        400,
        json={
            "errors": {
                "priority": "The priority selected is invalid.",
                "duedate": "Error parsing date",
            }
        },
    )
    replay("create_invalid_priority", {0: fault})

    result = await client.create_issue(replace(PARAMS, priority="NoSuchPriority"))

    assert result["error"] == {
        "code": "INVALID_PRIORITY",
        "message": (
            f"{INVALID} Valid priorities: Highest, High, Medium, Low, Lowest. "
            "Other errors: duedate: Error parsing date."
        ),
    }
