"""Tests for how JiraClient.update_issue reports an invalid priority."""

import httpx
import pytest

from simple_jira_mcp.jira.client import UpdateIssueParams

EDITMETA_URL = "https://example.atlassian.net/rest/api/3/issue/ONE-1/editmeta"


INVALID = "Priority 'NoSuchPriority' is not valid for ONE-1."


@pytest.mark.parametrize(
    "faults,message",
    [
        ({}, f"{INVALID} Valid priorities: Highest, High, Medium, Low, Lowest."),
        ({1: httpx.Response(200, json={"fields": {}})}, INVALID),
        ({1: httpx.Response(200, json={"fields": None})}, INVALID),
        ({1: httpx.Response(200, json={"fields": {"priority": None}})}, INVALID),
        (
            {
                1: httpx.Response(
                    200, json={"fields": {"priority": {"allowedValues": None}}}
                )
            },
            INVALID,
        ),
        ({1: httpx.Response(500)}, INVALID),
    ],
    ids=[
        "recorded",
        "no-priority-field",
        "null-fields",
        "null-priority",
        "null-allowed-values",
        "editmeta-500",
    ],
)
async def test_update_issue_unknown_priority(client, replay, faults, message):
    jira = replay("update_invalid_priority", faults)

    result = await client.update_issue(
        "ONE-1", UpdateIssueParams(priority="NoSuchPriority")
    )

    assert [(r.method, str(r.url)) for r in jira.requests] == [
        ("PUT", "https://example.atlassian.net/rest/api/3/issue/ONE-1"),
        ("GET", EDITMETA_URL),
    ]
    assert result["error"] == {"code": "INVALID_PRIORITY", "message": message}


async def test_update_issue_raw_priority_error_passes_through(client, replay):
    """A priority sent through fields gets Jira's message, with no editmeta lookup."""
    jira = replay("update_invalid_priority")

    params = UpdateIssueParams(fields={"priority": {"id": "99"}})
    result = await client.update_issue("ONE-1", params)

    assert len(jira.requests) == 1
    assert result["error"] == {
        "code": "VALIDATION_ERROR",
        "message": "priority: Specify the Priority (name) in the string format",
    }


@pytest.mark.parametrize(
    "status,body,code,message",
    [
        (
            403,
            {"errors": {"priority": "Forbidden"}},
            "JIRA_ERROR",
            "priority: Forbidden",
        ),
        (
            400,
            {"errors": {"summary": "Must not contain priority: High"}},
            "VALIDATION_ERROR",
            "summary: Must not contain priority: High",
        ),
        (
            400,
            {"errorMessages": ["priority: High"]},
            "VALIDATION_ERROR",
            "priority: High",
        ),
    ],
)
async def test_priority_mention_does_not_trigger_editmeta(
    client, replay, status, body, code, message
):
    jira = replay("update_invalid_priority", {0: httpx.Response(status, json=body)})
    result = await client.update_issue("ONE-1", UpdateIssueParams(priority="High"))
    assert [r.method for r in jira.requests] == ["PUT"]
    assert result["error"] == {"code": code, "message": message}


async def test_update_issue_priority_error_preserves_other_field_errors(client, replay):
    """Sibling field errors are kept when priority triggers editmeta lookup."""
    fault = httpx.Response(
        400,
        json={
            "errors": {
                "priority": "Invalid priority",
                "duedate": "Error parsing date",
            }
        },
    )
    replay("update_invalid_priority", {0: fault})

    result = await client.update_issue(
        "ONE-1",
        UpdateIssueParams(priority="NoSuchPriority", fields={"duedate": "bad"}),
    )

    assert result["error"] == {
        "code": "INVALID_PRIORITY",
        "message": (
            f"{INVALID} Valid priorities: Highest, High, Medium, Low, Lowest. "
            "Other errors: duedate: Error parsing date."
        ),
    }
