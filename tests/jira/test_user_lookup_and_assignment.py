"""Tests for user lookup and issue assignment HTTP errors and malformed responses."""

import httpx
import pytest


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
        (404, "ISSUE_NOT_FOUND"),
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
