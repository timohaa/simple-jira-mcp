"""Tests for sprint tool validation and config selection."""

from unittest.mock import AsyncMock

import pytest

from simple_jira_mcp.jira.client import (
    CreateSprintParams,
    JiraClient,
    UpdateSprintParams,
)
from simple_jira_mcp.tools import sprint

pytestmark = pytest.mark.usefixtures("clean_config")

SCOPE_REQUIRED = "Either project_key or board_id is required"
POSITIVE_BOARD = "board_id must be a positive integer"
POSITIVE_SPRINT = "sprint_id must be a positive integer"
END_AFTER_START = "end_date must be after start_date"


def assert_validation_error(result, message):
    assert result["isError"] is True
    assert result["error"]["code"] == "VALIDATION_ERROR"
    assert message in result["error"]["message"]


@pytest.mark.parametrize(
    "kwargs,message",
    [
        ({}, SCOPE_REQUIRED),
        ({"project_key": "  "}, SCOPE_REQUIRED),
        ({"project_key": "bad key"}, "Invalid project key format: 'BAD KEY'"),
        ({"project_key": "1"}, "Invalid project key format: '1'"),
        ({"board_id": 0}, POSITIVE_BOARD),
        ({"board_id": -4}, POSITIVE_BOARD),
        ({"project_key": "ONE", "state": ""}, "Invalid state: ''"),
        ({"project_key": "ONE", "state": "active,done"}, "Invalid state: 'active,"),
    ],
    ids=[
        "no-scope",
        "blank-project",
        "project-with-space",
        "numeric-project",
        "board-zero",
        "board-negative",
        "empty-state",
        "unknown-state",
    ],
)
async def test_list_sprints_validation(two_configs, kwargs, message):
    result = await sprint.list_sprints(**kwargs)

    assert_validation_error(result, message)


@pytest.mark.parametrize(
    "sprint_id,issue_keys,message",
    [
        (0, ["ONE-1"], POSITIVE_SPRINT),
        (-1, ["ONE-1"], POSITIVE_SPRINT),
        (5, [], "At least one issue key is required"),
        (5, ["invalid"], "Invalid issue key format: 'INVALID'"),
        (5, ["ONE-1", "ONE-2/x"], "Invalid issue key format: 'ONE-2/X'"),
        (5, [""], "Invalid issue key format: ''"),
    ],
    ids=[
        "sprint-zero",
        "sprint-negative",
        "no-keys",
        "bad-key",
        "second-key-bad",
        "empty-key",
    ],
)
async def test_move_validation(two_configs, sprint_id, issue_keys, message):
    result = await sprint.move_issues_to_sprint(sprint_id, issue_keys)

    assert_validation_error(result, message)


@pytest.mark.parametrize(
    "tool,kwargs,message",
    [
        (sprint.list_sprints, {"board_id": True}, POSITIVE_BOARD),
        (sprint.create_sprint, {"board_id": True, "name": "Sprint 1"}, POSITIVE_BOARD),
        (
            sprint.update_sprint,
            {"sprint_id": True, "name": "Sprint 1"},
            POSITIVE_SPRINT,
        ),
        (sprint.start_sprint, {"sprint_id": True}, POSITIVE_SPRINT),
        (sprint.close_sprint, {"sprint_id": True}, POSITIVE_SPRINT),
        (
            sprint.move_issues_to_sprint,
            {"sprint_id": True, "issue_keys": ["ONE-1"]},
            POSITIVE_SPRINT,
        ),
    ],
    ids=[
        "list_sprints",
        "create_sprint",
        "update_sprint",
        "start_sprint",
        "close_sprint",
        "move_issues_to_sprint",
    ],
)
async def test_boolean_id_validation(tool, kwargs, message):
    result = await tool(**kwargs)

    assert_validation_error(result, message)


@pytest.mark.parametrize(
    "tool,kwargs",
    [
        (sprint.list_sprints, {"project_key": "ONE"}),
        (sprint.move_issues_to_sprint, {"sprint_id": 5, "issue_keys": ["ONE-1"]}),
        (sprint.list_boards, {}),
        (sprint.create_sprint, {"board_id": 1, "name": "Sprint 1"}),
        (sprint.update_sprint, {"sprint_id": 1, "name": "Sprint 1"}),
        (sprint.start_sprint, {"sprint_id": 1}),
        (sprint.close_sprint, {"sprint_id": 1}),
        (sprint.move_issues_to_backlog, {"issue_keys": ["ONE-1"]}),
    ],
    ids=[
        "list_sprints",
        "move_issues_to_sprint",
        "list_boards",
        "create_sprint",
        "update_sprint",
        "start_sprint",
        "close_sprint",
        "move_issues_to_backlog",
    ],
)
async def test_sprint_tools_without_configs(tool, kwargs):
    result = await tool(**kwargs)

    assert result["error"] == {
        "code": "CONFIG_NOT_FOUND",
        "message": "No configuration available",
    }


async def test_unknown_config(two_configs):
    list_result = await sprint.list_sprints(board_id=1, config_id="unknown")
    move_result = await sprint.move_issues_to_sprint(5, ["ONE-1"], config_id="unknown")

    assert list_result["error"]["code"] == "CONFIG_NOT_FOUND"
    assert move_result["error"]["code"] == "CONFIG_NOT_FOUND"


@pytest.mark.parametrize(
    "config_id,used_config", [(None, "default"), ("second", "second")]
)
async def test_list_sprints_normalizes_and_forwards(
    two_configs, monkeypatch, config_id, used_config
):
    calls = []

    async def list_sprints(self, **kwargs):
        calls.append((self.config.id, kwargs))
        return {"sprints": []}

    monkeypatch.setattr(JiraClient, "list_sprints", list_sprints)

    result = await sprint.list_sprints(
        project_key=" one ", state="Active, future,active", config_id=config_id
    )

    assert result == {"sprints": []}
    assert calls == [
        (
            used_config,
            {"project_key": "ONE", "board_id": None, "states": ["active", "future"]},
        )
    ]


async def test_list_sprints_board_id_wins_over_project(two_configs, monkeypatch):
    method = AsyncMock(return_value={"sprints": []})
    monkeypatch.setattr(JiraClient, "list_sprints", method)

    await sprint.list_sprints(project_key="not a key", board_id=4)

    method.assert_awaited_once_with(
        project_key=None, board_id=4, states=["active", "future"]
    )


async def test_move_normalizes_and_dedupes(two_configs, monkeypatch):
    calls = []

    async def move_issues_to_sprint(self, sprint_id, issue_keys):
        calls.append((self.config.id, sprint_id, issue_keys))
        return {"sprint_id": sprint_id, "moved": issue_keys}

    monkeypatch.setattr(JiraClient, "move_issues_to_sprint", move_issues_to_sprint)

    result = await sprint.move_issues_to_sprint(
        5, [" one-1", "ONE-2", "ONE-1"], config_id="second"
    )

    assert calls == [("second", 5, ["ONE-1", "ONE-2"])]
    assert result == {"sprint_id": 5, "moved": ["ONE-1", "ONE-2"]}


@pytest.mark.parametrize(
    "kwargs,message",
    [
        ({"project_key": ""}, "Invalid project key format: ''"),
        ({"project_key": "   "}, "Invalid project key format: ''"),
        ({"project_key": "bad key"}, "Invalid project key format: 'BAD KEY'"),
        ({"board_type": ""}, "Invalid board_type: ''"),
        ({"board_type": "invalid"}, "Invalid board_type: 'invalid'"),
    ],
    ids=[
        "empty-project",
        "blank-project",
        "project-with-space",
        "empty-type",
        "unknown-type",
    ],
)
async def test_list_boards_validation(two_configs, kwargs, message):
    result = await sprint.list_boards(**kwargs)

    assert_validation_error(result, message)


async def test_list_boards_normalizes_and_forwards(client_method):
    method = client_method("list_boards")

    await sprint.list_boards(
        project_key=" one ", board_type=" Scrum ", config_id="second"
    )

    assert [config.id for config in method.configs] == ["second"]
    method.assert_awaited_once_with(project_key="ONE", board_type="scrum")


@pytest.mark.parametrize(
    "kwargs,message",
    [
        ({"board_id": 0, "name": "Sprint 1"}, POSITIVE_BOARD),
        ({"board_id": -2, "name": "Sprint 1"}, POSITIVE_BOARD),
        ({"board_id": 2, "name": ""}, "Sprint name is required"),
        ({"board_id": 2, "name": "   "}, "Sprint name is required"),
        (
            {"board_id": 2, "name": "S1", "start_date": "2026-06-01"},
            "Invalid start_date: '2026-06-01'",
        ),
        (
            {"board_id": 2, "name": "S1", "start_date": "2026-06-01T09:00:00"},
            "Invalid start_date: '2026-06-01T09:00:00'",
        ),
        (
            {"board_id": 2, "name": "S1", "end_date": "invalid"},
            "Invalid end_date: 'invalid'",
        ),
        (
            {
                "board_id": 2,
                "name": "S1",
                "start_date": "2026-06-15T09:00:00Z",
                "end_date": "2026-06-01T09:00:00Z",
            },
            END_AFTER_START,
        ),
        (
            {
                "board_id": 2,
                "name": "S1",
                "start_date": "2026-06-01T09:00:00Z",
                "end_date": "2026-06-01T09:00:00Z",
            },
            END_AFTER_START,
        ),
        (
            {
                "board_id": 2,
                "name": "S1",
                "start_date": "2026-06-01T09:00:00.000100Z",
                "end_date": "2026-06-01T09:00:00.000900Z",
            },
            END_AFTER_START,
        ),
    ],
    ids=[
        "board-zero",
        "board-negative",
        "empty-name",
        "blank-name",
        "date-only-start",
        "naive-start",
        "invalid-end",
        "end-before-start",
        "end-equals-start",
        "end-equals-start-after-ms-truncation",
    ],
)
async def test_create_sprint_validation(two_configs, kwargs, message):
    result = await sprint.create_sprint(**kwargs)

    assert_validation_error(result, message)


async def test_create_sprint_normalizes_and_forwards(client_method):
    method = client_method("create_sprint")

    await sprint.create_sprint(
        2,
        " Sprint 1 ",
        start_date="2026-06-01T09:00:00Z",
        end_date="2026-06-15T17:00:00+03:00",
        goal="Ship v1",
        config_id="second",
    )

    assert [config.id for config in method.configs] == ["second"]
    method.assert_awaited_once_with(
        CreateSprintParams(
            board_id=2,
            name="Sprint 1",
            start_date="2026-06-01T09:00:00.000Z",
            end_date="2026-06-15T17:00:00.000+03:00",
            goal="Ship v1",
        )
    )


@pytest.mark.parametrize(
    "kwargs,message",
    [
        ({"sprint_id": 0, "name": "S1"}, POSITIVE_SPRINT),
        ({"sprint_id": 5}, "No sprint fields to update"),
        ({"sprint_id": 5, "name": "   "}, "Sprint name must not be empty"),
        ({"sprint_id": 5, "start_date": "2026-06-01"}, "Invalid start_date"),
        ({"sprint_id": 5, "end_date": "2026-06-01T10:00:00"}, "Invalid end_date"),
        (
            {
                "sprint_id": 5,
                "start_date": "2026-06-10T09:00:00Z",
                "end_date": "2026-06-05T09:00:00Z",
            },
            END_AFTER_START,
        ),
    ],
    ids=[
        "sprint-zero",
        "no-fields",
        "blank-name",
        "date-only-start",
        "naive-end",
        "end-before-start",
    ],
)
async def test_update_sprint_validation(two_configs, kwargs, message):
    result = await sprint.update_sprint(**kwargs)

    assert_validation_error(result, message)


async def test_update_sprint_forwards_and_allows_empty_goal(client_method):
    method = client_method("update_sprint")

    await sprint.update_sprint(
        5,
        name=" Sprint 5 ",
        start_date="2026-06-01T09:00:00Z",
        goal="",
        config_id="second",
    )

    assert [config.id for config in method.configs] == ["second"]
    method.assert_awaited_once_with(
        5,
        UpdateSprintParams(
            name="Sprint 5",
            start_date="2026-06-01T09:00:00.000Z",
            end_date=None,
            goal="",
        ),
    )


@pytest.mark.parametrize(
    "kwargs,message",
    [
        ({"sprint_id": 0}, POSITIVE_SPRINT),
        ({"sprint_id": 5, "start_date": "2026-06-01"}, "Invalid start_date"),
        (
            {
                "sprint_id": 5,
                "start_date": "2026-06-10T09:00:00Z",
                "end_date": "2026-06-01T09:00:00Z",
            },
            END_AFTER_START,
        ),
    ],
    ids=["sprint-zero", "date-only-start", "end-before-start"],
)
async def test_start_sprint_validation(two_configs, kwargs, message):
    result = await sprint.start_sprint(**kwargs)

    assert_validation_error(result, message)


async def test_start_sprint_forwards(client_method):
    start_method = client_method("start_sprint")

    await sprint.start_sprint(
        5,
        start_date="2026-06-01T09:00:00Z",
        end_date="2026-06-15T17:00:00Z",
        goal="Goal",
    )

    start_method.assert_awaited_once_with(
        5,
        start_date="2026-06-01T09:00:00.000Z",
        end_date="2026-06-15T17:00:00.000Z",
        goal="Goal",
    )


async def test_close_sprint_forwards(client_method):
    close_method = client_method("close_sprint")

    await sprint.close_sprint(5, config_id="second")

    assert [config.id for config in close_method.configs] == ["second"]
    close_method.assert_awaited_once_with(5)


async def test_close_sprint_validation(two_configs):
    result = await sprint.close_sprint(0)

    assert_validation_error(result, POSITIVE_SPRINT)


@pytest.mark.parametrize(
    "issue_keys,message",
    [
        ([], "At least one issue key is required"),
        (["invalid"], "Invalid issue key format: 'INVALID'"),
        (["ONE-1", "bad"], "Invalid issue key format: 'BAD'"),
    ],
    ids=["no-keys", "bad-key", "second-key-bad"],
)
async def test_move_issues_to_backlog_validation(two_configs, issue_keys, message):
    result = await sprint.move_issues_to_backlog(issue_keys)

    assert_validation_error(result, message)


async def test_move_issues_to_backlog_normalizes_and_dedupes(client_method):
    method = client_method("move_issues_to_backlog")

    await sprint.move_issues_to_backlog(
        [" one-1 ", "ONE-2", "ONE-1"], config_id="second"
    )

    assert [config.id for config in method.configs] == ["second"]
    method.assert_awaited_once_with(["ONE-1", "ONE-2"])
