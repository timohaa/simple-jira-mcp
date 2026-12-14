"""Tests for moving issues to the backlog: batching, partial failure, errors."""

import httpx
import pytest


async def test_move_issue_to_backlog_on_recorded_site(client, replay):
    jira = replay("move_issues_to_backlog")

    result = await client.move_issues_to_backlog(["ONE-1"])

    assert str(jira.requests[0].url) == (
        "https://example.atlassian.net/rest/agile/1.0/backlog/issue"
    )
    assert jira.sent(0) == {"issues": ["ONE-1"]}
    assert result == {"moved": ["ONE-1"]}


async def test_move_issues_to_backlog_batches_of_50(client, replay):
    jira = replay(["move_issues_to_backlog"] * 3)

    keys = [f"ONE-{i}" for i in range(1, 121)]
    result = await client.move_issues_to_backlog(keys)

    assert [len(jira.sent(i)["issues"]) for i in range(3)] == [50, 50, 20]
    assert jira.sent(0)["issues"][0] == "ONE-1"
    assert jira.sent(2)["issues"][-1] == "ONE-120"
    assert result == {"moved": keys}


async def test_move_issues_to_backlog_partial_failure(client, replay):
    """The second batch fails with a built 400 after the first was recorded."""
    fault = httpx.Response(400, json={"errorMessages": ["Issue cannot be moved"]})
    replay(["move_issues_to_backlog"] * 2, {1: fault})

    keys = [f"ONE-{i}" for i in range(1, 52)]
    result = await client.move_issues_to_backlog(keys)

    message = result["error"]["message"]
    assert result["error"]["code"] == "VALIDATION_ERROR"
    assert message.startswith(
        "Issue cannot be moved Already moved before the failure: ONE-1, ONE-2,"
    )
    assert message.endswith(", ONE-49, ONE-50.")


@pytest.mark.parametrize(
    "status,code",
    [
        (400, "VALIDATION_ERROR"),
        (401, "AUTH_FAILED"),
        (404, "ISSUE_NOT_FOUND"),
        (429, "RATE_LIMITED"),
        (500, "JIRA_ERROR"),
    ],
)
async def test_move_issues_to_backlog_http_errors(
    client, patch_async_client, status, code
):
    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(status, json={})))

    result = await client.move_issues_to_backlog(["ONE-1"])

    assert result["error"]["code"] == code
    assert "moved before" not in result["error"]["message"]
