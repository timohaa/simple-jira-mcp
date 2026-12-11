"""Tests for board pagination, sprint lifecycle errors, and backlog batching."""

import json

import httpx
import pytest

from simple_jira_mcp.jira.client import CreateSprintParams, UpdateSprintParams


async def test_list_boards_paginates_and_forwards_filters(client, patch_async_client):
    requests = []

    def handler(request):
        requests.append(request)
        if request.url.params["startAt"] == "0":
            return httpx.Response(
                200,
                json={
                    "values": [
                        {
                            "id": 1,
                            "name": "Board A",
                            "type": "scrum",
                            "location": {"projectKey": "ONE"},
                        }
                    ],
                    "isLast": False,
                },
            )
        return httpx.Response(
            200,
            json={
                "values": [{"id": 2, "name": "Board B", "type": "simple"}],
                "isLast": True,
            },
        )

    patch_async_client(httpx.MockTransport(handler))
    result = await client.list_boards(project_key="ONE", board_type="scrum")

    assert [dict(r.url.params) for r in requests] == [
        {
            "projectKeyOrId": "ONE",
            "type": "scrum",
            "startAt": "0",
            "maxResults": "50",
        },
        {
            "projectKeyOrId": "ONE",
            "type": "scrum",
            "startAt": "1",
            "maxResults": "50",
        },
    ]
    assert result == {
        "boards": [
            {"id": 1, "name": "Board A", "type": "scrum", "project_key": "ONE"},
            {"id": 2, "name": "Board B", "type": "simple", "project_key": None},
        ]
    }


@pytest.mark.parametrize(
    "status,code",
    [
        (400, "VALIDATION_ERROR"),
        (401, "AUTH_FAILED"),
        (404, "BOARD_NOT_FOUND"),
        (429, "RATE_LIMITED"),
        (500, "JIRA_ERROR"),
    ],
)
async def test_list_boards_http_errors(client, patch_async_client, status, code):
    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(status, json={})))

    result = await client.list_boards(project_key="ONE", board_type=None)

    assert result["error"]["code"] == code


@pytest.mark.parametrize(
    "status,code",
    [
        (400, "VALIDATION_ERROR"),
        (401, "AUTH_FAILED"),
        (404, "BOARD_NOT_FOUND"),
        (429, "RATE_LIMITED"),
        (500, "JIRA_ERROR"),
    ],
)
async def test_create_sprint_http_errors(client, patch_async_client, status, code):
    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(status, json={})))

    result = await client.create_sprint(CreateSprintParams(board_id=2, name="Sprint 1"))

    assert result["error"]["code"] == code


@pytest.mark.parametrize("body", ["not json", "[]", "{}"])
async def test_create_sprint_malformed_body(client, patch_async_client, body):
    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(201, content=body)))

    result = await client.create_sprint(CreateSprintParams(board_id=2, name="Sprint 1"))

    assert result["error"] == {
        "code": "JIRA_ERROR",
        "message": "Invalid JSON response from Jira API",
    }


@pytest.mark.parametrize(
    "status,code",
    [
        (400, "VALIDATION_ERROR"),
        (401, "AUTH_FAILED"),
        (404, "SPRINT_NOT_FOUND"),
        (429, "RATE_LIMITED"),
        (500, "JIRA_ERROR"),
    ],
)
async def test_update_sprint_http_errors(client, patch_async_client, status, code):
    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(status, json={})))

    result = await client.update_sprint(5, UpdateSprintParams(name="Sprint 5"))

    assert result["error"]["code"] == code


@pytest.mark.parametrize("body", ["not json", "[]", "{}"])
async def test_update_sprint_malformed_body(client, patch_async_client, body):
    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(200, content=body)))

    result = await client.update_sprint(5, UpdateSprintParams(name="Sprint 5"))

    assert result["error"] == {
        "code": "JIRA_ERROR",
        "message": "Invalid JSON response from Jira API",
    }


async def test_start_and_close_sprint_error_mapping(client, patch_async_client):
    sent = []

    def handler(request):
        sent.append((request.method, request.url.path, json.loads(request.content)))
        return httpx.Response(400, json={"errorMessages": ["Sprint cannot transition"]})

    patch_async_client(httpx.MockTransport(handler))
    started = await client.start_sprint(
        7, start_date="2026-06-01T09:00:00.000Z", end_date="2026-06-15T17:00:00.000Z"
    )
    closed = await client.close_sprint(7)

    assert started["error"] == {
        "code": "VALIDATION_ERROR",
        "message": "Sprint cannot transition",
    }
    assert closed["error"] == {
        "code": "VALIDATION_ERROR",
        "message": "Sprint cannot transition",
    }
    assert sent == [
        (
            "POST",
            "/rest/agile/1.0/sprint/7",
            {
                "startDate": "2026-06-01T09:00:00.000Z",
                "endDate": "2026-06-15T17:00:00.000Z",
                "state": "active",
            },
        ),
        ("POST", "/rest/agile/1.0/sprint/7", {"state": "closed"}),
    ]


async def test_move_issues_to_backlog_batches_of_50(client, patch_async_client):
    sent = []

    def handler(request):
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(204)

    patch_async_client(httpx.MockTransport(handler))
    keys = [f"ONE-{i}" for i in range(1, 121)]
    result = await client.move_issues_to_backlog(keys)

    assert [path for path, _ in sent] == ["/rest/agile/1.0/backlog/issue"] * 3
    assert [len(body["issues"]) for _, body in sent] == [50, 50, 20]
    assert sent[0][1]["issues"][0] == "ONE-1"
    assert sent[2][1]["issues"][-1] == "ONE-120"
    assert result == {"moved": keys}


async def test_move_issues_to_backlog_partial_failure(client, patch_async_client):
    calls = 0

    def handler(_):
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(204)
        return httpx.Response(400, json={"errorMessages": ["Issue cannot be moved"]})

    patch_async_client(httpx.MockTransport(handler))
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
