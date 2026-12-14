"""Tests for board listing, sprint lifecycle, and backlog moves and batching."""

import json

import httpx
import pytest

from simple_jira_mcp.jira.client import CreateSprintParams, UpdateSprintParams

RECORDED_SPRINT = {
    "id": 4,
    "name": "MCP Fixture Sprint Updated",
    "startDate": "2026-12-01T09:00:00.000Z",
    "endDate": "2026-12-15T17:00:00.000Z",
    "goal": "Updated fixture goal",
    "boardId": 2,
}


async def test_list_boards_of_recorded_project(client, replay):
    jira = replay("list_boards")

    result = await client.list_boards(project_key="ONE", board_type=None)

    assert str(jira.requests[0].url) == (
        "https://example.atlassian.net/rest/agile/1.0/board"
        "?projectKeyOrId=ONE&startAt=0&maxResults=50"
    )
    assert result == {
        "boards": [
            {"id": 2, "name": "ONE board", "type": "simple", "project_key": "ONE"}
        ]
    }


async def test_create_sprint_on_recorded_board(client, replay):
    jira = replay("create_sprint")

    result = await client.create_sprint(
        CreateSprintParams(
            board_id=2, name="MCP Fixture Sprint", goal="Initial fixture goal"
        )
    )

    assert jira.sent(0) == {
        "name": "MCP Fixture Sprint",
        "goal": "Initial fixture goal",
        "originBoardId": 2,
    }
    assert result == {
        "id": 4,
        "name": "MCP Fixture Sprint",
        "state": "future",
        "startDate": None,
        "endDate": None,
        "completeDate": None,
        "goal": "Initial fixture goal",
        "boardId": 2,
    }


async def test_create_sprint_on_missing_board_is_not_found(client, replay):
    replay("create_sprint_board_not_found")

    result = await client.create_sprint(
        CreateSprintParams(board_id=99999999, name="Missing board")
    )

    assert result["error"] == {
        "code": "BOARD_NOT_FOUND",
        "message": "Board 99999999 not found",
    }


async def test_update_recorded_sprint(client, replay):
    jira = replay("update_sprint")

    result = await client.update_sprint(
        4,
        UpdateSprintParams(
            name="MCP Fixture Sprint Updated",
            start_date="2026-12-01T09:00:00.000Z",
            end_date="2026-12-15T17:00:00.000Z",
            goal="Updated fixture goal",
        ),
    )

    assert jira.sent(0) == {
        "name": "MCP Fixture Sprint Updated",
        "startDate": "2026-12-01T09:00:00.000Z",
        "endDate": "2026-12-15T17:00:00.000Z",
        "goal": "Updated fixture goal",
    }
    assert result == {**RECORDED_SPRINT, "state": "future", "completeDate": None}


async def test_update_missing_sprint_is_not_found(client, replay):
    replay("update_sprint_not_found")

    result = await client.update_sprint(99999999, UpdateSprintParams(name="Missing"))

    assert result["error"] == {
        "code": "SPRINT_NOT_FOUND",
        "message": "Sprint 99999999 not found",
    }


async def test_start_then_close_recorded_sprint(client, replay):
    jira = replay(["start_sprint", "close_sprint"])

    started = await client.start_sprint(4)
    closed = await client.close_sprint(4)

    assert [str(request.url) for request in jira.requests] == [
        "https://example.atlassian.net/rest/agile/1.0/sprint/4"
    ] * 2
    assert [jira.sent(0), jira.sent(1)] == [{"state": "active"}, {"state": "closed"}]
    assert started == {**RECORDED_SPRINT, "state": "active", "completeDate": None}
    assert closed == {
        **RECORDED_SPRINT,
        "state": "closed",
        "completeDate": "2026-12-14T10:33:33.559Z",
    }


async def test_move_issue_to_backlog_on_recorded_site(client, replay):
    jira = replay("move_issues_to_backlog")

    result = await client.move_issues_to_backlog(["ONE-1"])

    assert str(jira.requests[0].url) == (
        "https://example.atlassian.net/rest/agile/1.0/backlog/issue"
    )
    assert jira.sent(0) == {"issues": ["ONE-1"]}
    assert result == {"moved": ["ONE-1"]}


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
