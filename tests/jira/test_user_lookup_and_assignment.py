"""Tests for user lookup and issue assignment: replayed results and errors."""

import httpx
import pytest


async def test_get_current_user_of_recorded_site(client, replay):
    jira = replay("get_current_user")

    result = await client.get_current_user()

    myself = "https://example.atlassian.net/rest/api/3/myself"
    assert str(jira.requests[0].url) == myself
    assert result == {
        "account_id": "account-1",
        "display_name": "User 1",
        "active": True,
        "account_type": "atlassian",
    }


@pytest.mark.parametrize(
    "recording,kwargs,query",
    [
        (
            "search_assignable_users_by_project",
            {"project_key": "ONE", "issue_key": None},
            "maxResults=50&project=ONE",
        ),
        (
            "search_assignable_users_by_issue",
            {"project_key": None, "issue_key": "ONE-1"},
            "maxResults=50&issueKey=ONE-1",
        ),
    ],
    ids=["by-project", "by-issue"],
)
async def test_search_assignable_users_of_recorded_site(
    client, replay, recording, kwargs, query
):
    jira = replay(recording)

    result = await client.search_assignable_users(query=None, max_results=50, **kwargs)

    assert str(jira.requests[0].url) == (
        f"https://example.atlassian.net/rest/api/3/user/assignable/search?{query}"
    )
    assert result == {
        "users": [
            {
                "account_id": "account-1",
                "display_name": "User 1",
                "active": True,
                "account_type": "atlassian",
            }
        ]
    }


@pytest.mark.parametrize(
    "recording,account_id",
    [("assign_issue", "account-1"), ("unassign_issue", None)],
    ids=["assign", "unassign"],
)
async def test_assign_issue_on_recorded_site(client, replay, recording, account_id):
    jira = replay(recording)

    result = await client.assign_issue("ONE-1", account_id)

    assert jira.requests[0].method == "PUT"
    assert jira.sent(0) == {"accountId": account_id}
    assert result == {
        "key": "ONE-1",
        "assignee_account_id": account_id,
        "url": "https://example.atlassian.net/browse/ONE-1",
    }


async def test_assign_missing_issue_is_not_found(client, replay):
    replay("assign_issue_not_found")

    result = await client.assign_issue("ONE-99999999", "account-1")

    assert result["error"] == {"code": "ISSUE_NOT_FOUND", "message": "Issue not found"}


@pytest.mark.parametrize(
    "status,code",
    [
        (400, "VALIDATION_ERROR"),
        (401, "AUTH_FAILED"),
        (404, "JIRA_ERROR"),
        (429, "RATE_LIMITED"),
        (500, "JIRA_ERROR"),
    ],
)
async def test_get_current_user_http_errors(client, patch_async_client, status, code):
    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(status, json={})))

    result = await client.get_current_user()

    assert result["error"]["code"] == code


@pytest.mark.parametrize("body", ["not json", "[]", '"text"', ""])
async def test_get_current_user_malformed_body(client, patch_async_client, body):
    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(200, content=body)))

    result = await client.get_current_user()

    assert result["error"] == {
        "code": "JIRA_ERROR",
        "message": "Invalid JSON response from Jira API",
    }


async def test_get_current_user_tolerates_non_standard_field_types(
    client, patch_async_client
):
    body = {"accountId": 123, "displayName": None, "active": "yes", "accountType": []}
    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(200, json=body)))

    result = await client.get_current_user()

    assert result == {
        "account_id": None,
        "display_name": None,
        "active": None,
        "account_type": None,
    }


async def test_get_current_user_connection_error(client, patch_async_client):
    def handler(_):
        raise httpx.ConnectError("boom")

    patch_async_client(httpx.MockTransport(handler))
    result = await client.get_current_user()

    assert result["error"] == {"code": "JIRA_ERROR", "message": "Request failed: boom"}


@pytest.mark.parametrize(
    "kwargs,status,code",
    [
        ({"project_key": "ONE", "issue_key": None}, 400, "VALIDATION_ERROR"),
        ({"project_key": "ONE", "issue_key": None}, 401, "AUTH_FAILED"),
        ({"project_key": "ONE", "issue_key": None}, 404, "PROJECT_NOT_FOUND"),
        ({"project_key": None, "issue_key": "ONE-1"}, 404, "ISSUE_NOT_FOUND"),
        ({"project_key": "ONE", "issue_key": None}, 429, "RATE_LIMITED"),
        ({"project_key": "ONE", "issue_key": None}, 500, "JIRA_ERROR"),
    ],
)
async def test_search_assignable_users_http_errors(
    client, patch_async_client, kwargs, status, code
):
    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(status, json={})))

    result = await client.search_assignable_users(query=None, max_results=50, **kwargs)

    assert result["error"]["code"] == code


@pytest.mark.parametrize("body", ["not json", "{}", "[1]", '["user"]', ""])
async def test_search_assignable_users_malformed_body(client, patch_async_client, body):
    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(200, content=body)))

    result = await client.search_assignable_users(
        project_key="ONE", issue_key=None, query="alice", max_results=10
    )

    assert result["error"] == {
        "code": "JIRA_ERROR",
        "message": "Invalid JSON response from Jira API",
    }


@pytest.mark.parametrize(
    "status,code",
    [
        (400, "VALIDATION_ERROR"),
        (401, "AUTH_FAILED"),
        (429, "RATE_LIMITED"),
        (500, "JIRA_ERROR"),
    ],
)
async def test_assign_issue_http_errors(client, patch_async_client, status, code):
    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(status, json={})))

    result = await client.assign_issue("ONE-1", "account-1")

    assert result["error"]["code"] == code


async def test_assign_issue_connection_error(client, patch_async_client):
    def handler(_):
        raise httpx.ConnectError("boom")

    patch_async_client(httpx.MockTransport(handler))
    result = await client.assign_issue("ONE-1", None)

    assert result["error"] == {"code": "JIRA_ERROR", "message": "Request failed: boom"}
