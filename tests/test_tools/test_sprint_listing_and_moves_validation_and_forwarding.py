"""Tests for sprint listing, board listing and issue moves in the sprint tools.

Also holds the checks every sprint tool shares: boolean IDs and missing configs.
"""

from unittest.mock import AsyncMock

import pytest

from simple_jira_mcp.jira.client import JiraClient
from simple_jira_mcp.tools import sprint
from tests.test_tools.sprint_errors import (
    POSITIVE_BOARD,
    POSITIVE_SPRINT,
    assert_validation_error,
)

pytestmark = pytest.mark.usefixtures("clean_config")

SCOPE_REQUIRED = "Either project_key or board_id is required"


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
