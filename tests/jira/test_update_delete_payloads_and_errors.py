"""Tests for Jira issue update and delete requests."""

import json

import httpx
import pytest

from simple_jira_mcp.jira.client import UpdateIssueParams


@pytest.fixture
def requests(replay):
    """Replay a recorded update of ONE-1 and return the requests sent."""
    return replay("update_issue").requests


async def test_update_issue_payload_and_result(client, requests):
    params = UpdateIssueParams(
        summary="New title",
        description="First.\n\nSecond.",
        priority="High",
        labels=[],
        assignee_account_id="acc-1",
        fields={"duedate": None, "customfield_10001": "x"},
    )
    result = await client.update_issue("ONE-1", params)

    assert len(requests) == 1
    assert requests[0].method == "PUT"
    assert requests[0].url.path == "/rest/api/3/issue/ONE-1"
    assert requests[0].headers["authorization"].startswith("Basic ")
    assert json.loads(requests[0].content) == {
        "fields": {
            "summary": "New title",
            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": "First."}],
                    },
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": "Second."}],
                    },
                ],
            },
            "priority": {"name": "High"},
            "labels": [],
            "assignee": {"accountId": "acc-1"},
            "duedate": None,
            "customfield_10001": "x",
        }
    }
    assert result == {
        "key": "ONE-1",
        "url": "https://example.atlassian.net/browse/ONE-1",
        "updated": [
            "assignee",
            "customfield_10001",
            "description",
            "duedate",
            "labels",
            "priority",
            "summary",
        ],
    }


@pytest.mark.parametrize(
    "params,fields,updated",
    [
        (UpdateIssueParams(summary="Title"), {"summary": "Title"}, ["summary"]),
        (
            UpdateIssueParams(fields={"assignee": None}),
            {"assignee": None},
            ["assignee"],
        ),
        (
            UpdateIssueParams(
                summary="Recorded issue, updated", labels=["mcp-fixture"]
            ),
            {"summary": "Recorded issue, updated", "labels": ["mcp-fixture"]},
            ["labels", "summary"],
        ),
    ],
    ids=["summary-only", "null-clears-field", "recorded-update"],
)
async def test_update_issue_sends_only_given_fields(
    client, requests, params, fields, updated
):
    result = await client.update_issue("ONE-1", params)

    assert [request.method for request in requests] == ["PUT"]
    assert json.loads(requests[0].content) == {"fields": fields}
    assert result == {
        "key": "ONE-1",
        "url": "https://example.atlassian.net/browse/ONE-1",
        "updated": updated,
    }


@pytest.mark.parametrize(
    "params,message",
    [
        (UpdateIssueParams(), "No fields to update"),
        (UpdateIssueParams(fields={}), "No fields to update"),
        (
            UpdateIssueParams(summary="A", labels=["x"], fields={"summary": "B"}),
            "Specify summary either directly or in fields",
        ),
        (
            UpdateIssueParams(assignee_account_id="a", fields={"assignee": None}),
            "Specify assignee either directly or in fields",
        ),
    ],
    ids=["no-params", "empty-fields", "summary-twice", "assignee-twice"],
)
async def test_update_issue_rejects_without_request(client, requests, params, message):
    result = await client.update_issue("ONE-1", params)

    assert result["error"] == {"code": "VALIDATION_ERROR", "message": message}
    assert requests == []


async def test_delete_issue_with_subtasks_sends_flag(client, patch_async_client):
    """The recording deletes without subtasks; this pins the true flag."""
    sent = []

    def handler(request):
        sent.append(request)
        return httpx.Response(204)

    patch_async_client(httpx.MockTransport(handler))
    result = await client.delete_issue("ONE-123", delete_subtasks=True)

    assert len(sent) == 1
    assert sent[0].method == "DELETE"
    assert sent[0].url.path == "/rest/api/3/issue/ONE-123"
    assert dict(sent[0].url.params) == {"deleteSubtasks": "true"}
    assert result == {"key": "ONE-123", "deleted": True}


ERROR_RESPONSES = [
    (httpx.Response(401), "AUTH_FAILED", "Invalid credentials"),
    (httpx.Response(404), "ISSUE_NOT_FOUND", "Issue not found"),
    (httpx.Response(429), "RATE_LIMITED", "Too many requests to Jira API"),
    (
        httpx.Response(400, json={"errors": {"summary": "Too long"}}),
        "VALIDATION_ERROR",
        "summary: Too long",
    ),
    (
        httpx.Response(403, json={"errorMessages": ["No permission"]}),
        "JIRA_ERROR",
        "No permission",
    ),
    (httpx.Response(500, text="oops"), "JIRA_ERROR", "Jira API error: 500"),
]


@pytest.mark.parametrize("operation", ["update", "delete"])
@pytest.mark.parametrize(
    "response,code,message",
    ERROR_RESPONSES,
    ids=["401", "404", "429", "400-field-errors", "403-error-messages", "500-text"],
)
async def test_error_responses(
    client, patch_async_client, operation, response, code, message
):
    patch_async_client(httpx.MockTransport(lambda _: response))

    if operation == "update":
        result = await client.update_issue("ONE-123", UpdateIssueParams(summary="T"))
    else:
        result = await client.delete_issue("ONE-123")

    assert result == {"isError": True, "error": {"code": code, "message": message}}


@pytest.mark.parametrize("operation", ["update", "delete"])
async def test_request_failure(client, patch_async_client, operation):
    def handler(request):
        raise httpx.ConnectError("boom", request=request)

    patch_async_client(httpx.MockTransport(handler))

    if operation == "update":
        result = await client.update_issue("ONE-123", UpdateIssueParams(summary="T"))
    else:
        result = await client.delete_issue("ONE-123")

    assert result["error"]["code"] == "JIRA_ERROR"
    assert "Request failed" in result["error"]["message"]


async def test_delete_issue_on_recorded_site(client, replay):
    jira = replay("delete_issue")

    result = await client.delete_issue("ONE-3")

    assert jira.requests[0].method == "DELETE"
    assert dict(jira.requests[0].url.params) == {"deleteSubtasks": "false"}
    assert result == {"key": "ONE-3", "deleted": True}


async def test_delete_missing_issue_is_not_found(client, replay):
    replay("delete_issue_not_found")

    result = await client.delete_issue("ONE-99999999")

    assert result["error"] == {"code": "ISSUE_NOT_FOUND", "message": "Issue not found"}
