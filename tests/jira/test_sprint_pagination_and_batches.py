"""Tests for sprint listing pagination, board skipping and move batching."""

import json
from pathlib import Path

import httpx
import pytest

from simple_jira_mcp.jira import agile

BY_BOARD = Path(__file__).parent.parent / "fixtures" / "list_sprints_by_board.json"


RECORDED_FUTURE_SPRINTS = [
    {
        "id": 3,
        "name": "ONE Sprint 1",
        "state": "future",
        "startDate": None,
        "endDate": None,
        "completeDate": None,
        "goal": None,
        "boardId": 2,
    },
    {
        "id": 5,
        "name": "MCP Fixture Sprint Updated",
        "state": "future",
        "startDate": "2026-12-01T09:00:00.000Z",
        "endDate": "2026-12-15T17:00:00.000Z",
        "completeDate": None,
        "goal": "Updated fixture goal",
        "boardId": 2,
    },
]


async def test_list_sprints_by_board(client, replay):
    jira = replay("list_sprints_by_board")

    result = await client.list_sprints(
        project_key=None, board_id=2, states=["active", "future"]
    )

    assert len(jira.requests) == 1
    assert jira.requests[0].url.path == "/rest/agile/1.0/board/2/sprint"
    params = dict(jira.requests[0].url.params)
    assert params["state"] == "active,future"
    assert params["startAt"] == "0"
    assert jira.requests[0].headers["authorization"].startswith("Basic ")
    assert result == {
        "sprints": [{**sprint, "boardName": None} for sprint in RECORDED_FUTURE_SPRINTS]
    }


async def test_list_sprints_by_project_paginates_and_skips_kanban_boards(
    client, replay, monkeypatch
):
    """Recorded with a page size of 1: three boards, two of them kanban."""
    monkeypatch.setattr(agile, "PAGE_SIZE", 1)
    jira = replay("list_sprints_paged_with_kanban_boards")

    result = await client.list_sprints(
        project_key="ONE", board_id=None, states=["active", "future"]
    )

    assert [(r.url.path, r.url.params["startAt"]) for r in jira.requests] == [
        ("/rest/agile/1.0/board", "0"),
        ("/rest/agile/1.0/board", "1"),
        ("/rest/agile/1.0/board", "2"),
        ("/rest/agile/1.0/board/2/sprint", "0"),
        ("/rest/agile/1.0/board/2/sprint", "1"),
        ("/rest/agile/1.0/board/3/sprint", "0"),
        ("/rest/agile/1.0/board/4/sprint", "0"),
    ]
    assert result == {
        "sprints": [
            {**sprint, "boardName": "ONE board"} for sprint in RECORDED_FUTURE_SPRINTS
        ]
    }


async def test_list_sprints_explicit_board_without_sprints_errors(client, replay):
    replay("list_sprints_kanban_board")

    result = await client.list_sprints(project_key=None, board_id=3, states=["active"])

    assert result["error"] == {
        "code": "VALIDATION_ERROR",
        "message": "The board does not support sprints",
    }


async def test_list_sprints_no_boards(client, replay):
    """MCPNB was a temporary business project, which has no boards."""
    jira = replay("list_sprints_no_boards")

    result = await client.list_sprints(
        project_key="MCPNB", board_id=None, states=["active"]
    )

    assert result == {"sprints": []}
    assert len(jira.requests) == 1


@pytest.mark.parametrize(
    "status,code",
    [
        (401, "AUTH_FAILED"),
        (404, "BOARD_NOT_FOUND"),
        (429, "RATE_LIMITED"),
        (500, "JIRA_ERROR"),
    ],
)
async def test_list_sprints_http_errors(client, patch_async_client, status, code):
    patch_async_client(
        httpx.MockTransport(lambda request: httpx.Response(status, json={}))
    )
    result = await client.list_sprints(project_key=None, board_id=9, states=["active"])

    assert result["error"]["code"] == code


async def test_list_sprints_page_error_after_first_page(client, replay, monkeypatch):
    """A built 429 replaces the second recorded sprint page of board 2."""
    monkeypatch.setattr(agile, "PAGE_SIZE", 1)
    jira = replay("list_sprints_paged_with_kanban_boards", {4: httpx.Response(429)})

    result = await client.list_sprints(
        project_key="ONE", board_id=None, states=["active", "future"]
    )

    assert len(jira.requests) == 5
    assert result["error"]["code"] == "RATE_LIMITED"


async def test_list_sprints_stops_on_empty_page(client, replay):
    """An empty page that claims more pages follow is a built fault."""
    empty = httpx.Response(200, json={"values": [], "isLast": False})
    jira = replay("list_sprints_by_board", {0: empty})

    result = await client.list_sprints(
        project_key=None, board_id=2, states=["active", "future"]
    )

    assert result == {"sprints": []}
    assert len(jira.requests) == 1


@pytest.mark.parametrize("is_last", [None, 0, "", "false"])
async def test_list_sprints_stops_on_non_boolean_is_last(client, replay, is_last):
    """A null or non-boolean isLast must not trigger another pagination request.

    The site always sends a boolean, so the recorded page gets a built isLast.
    """
    page = json.loads(BY_BOARD.read_text())[0]["response"]["body"]
    jira = replay(
        "list_sprints_by_board",
        {0: httpx.Response(200, json={**page, "isLast": is_last})},
    )

    result = await client.list_sprints(
        project_key=None, board_id=2, states=["active", "future"]
    )

    assert [s["id"] for s in result["sprints"]] == [3, 5]
    assert len(jira.requests) == 1


async def test_list_sprints_connection_error(client, patch_async_client):
    def handler(request):
        raise httpx.ConnectError("boom")

    patch_async_client(httpx.MockTransport(handler))
    result = await client.list_sprints(project_key=None, board_id=1, states=["active"])

    assert result["error"] == {"code": "JIRA_ERROR", "message": "Request failed: boom"}


async def test_move_issues_batches_of_50(client, replay):
    jira = replay(["move_issues_to_sprint"] * 3)

    keys = [f"ONE-{i}" for i in range(1, 121)]
    result = await client.move_issues_to_sprint(4, keys)

    assert [len(jira.sent(i)["issues"]) for i in range(3)] == [50, 50, 20]
    assert jira.sent(2)["issues"][-1] == "ONE-120"
    assert result == {"sprint_id": 4, "moved": keys}


async def test_move_issues_partial_failure_reports_moved(client, replay):
    """The second batch fails with a built 400 after the first was recorded."""
    fault = httpx.Response(400, json={"errorMessages": ["Sprint is closed"]})
    replay(["move_issues_to_sprint"] * 2, {1: fault})

    keys = [f"ONE-{i}" for i in range(1, 52)]
    result = await client.move_issues_to_sprint(4, keys)

    assert result["error"]["code"] == "VALIDATION_ERROR"
    assert result["error"]["message"].startswith("Sprint is closed Already moved")
    assert "ONE-1," in result["error"]["message"]
    assert "ONE-51" not in result["error"]["message"]


@pytest.mark.parametrize(
    "status,code",
    [
        (400, "VALIDATION_ERROR"),
        (401, "AUTH_FAILED"),
        (429, "RATE_LIMITED"),
        (500, "JIRA_ERROR"),
    ],
)
async def test_move_issues_http_errors(client, patch_async_client, status, code):
    patch_async_client(
        httpx.MockTransport(lambda request: httpx.Response(status, json={}))
    )
    result = await client.move_issues_to_sprint(12, ["ONE-1"])

    assert result["error"]["code"] == code
    assert "moved before" not in result["error"]["message"]
