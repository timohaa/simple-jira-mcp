"""Tests for create, update, start and close sprint tool validation."""

import pytest

from simple_jira_mcp.jira.client import CreateSprintParams, UpdateSprintParams
from simple_jira_mcp.tools import sprint
from tests.test_tools.sprint_errors import (
    POSITIVE_BOARD,
    POSITIVE_SPRINT,
    assert_validation_error,
)

pytestmark = pytest.mark.usefixtures("clean_config")

END_AFTER_START = "end_date must be after start_date"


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
