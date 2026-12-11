"""Tests for get_current_user and search_assignable_users validation and forwarding."""

import pytest

from simple_jira_mcp.tools import user

pytestmark = pytest.mark.usefixtures("clean_config")

USER_TOOLS = [
    (user.get_current_user, {}),
    (user.search_assignable_users, {"project_key": "ONE"}),
]
USER_TOOL_IDS = ["get_current_user", "search_assignable_users"]


@pytest.mark.parametrize("tool,kwargs", USER_TOOLS, ids=USER_TOOL_IDS)
async def test_user_tools_without_configs(tool, kwargs):
    result = await tool(**kwargs)

    assert result["error"] == {
        "code": "CONFIG_NOT_FOUND",
        "message": "No configuration available",
    }


@pytest.mark.parametrize("tool,kwargs", USER_TOOLS, ids=USER_TOOL_IDS)
async def test_user_tools_unknown_config(two_configs, tool, kwargs):
    result = await tool(**kwargs, config_id="unknown")

    assert result["error"] == {
        "code": "CONFIG_NOT_FOUND",
        "message": "Configuration 'unknown' not found",
    }


@pytest.mark.parametrize(
    "config_id,used_config", [(None, "default"), ("second", "second")]
)
async def test_get_current_user_forwards(client_method, config_id, used_config):
    method = client_method("get_current_user")

    result = await user.get_current_user(config_id=config_id)

    assert result == {"success": True}
    assert [config.id for config in method.configs] == [used_config]
    method.assert_awaited_once_with()


@pytest.mark.parametrize(
    "kwargs,message",
    [
        ({}, "Either project_key or issue_key is required"),
        ({"project_key": "  "}, "Either project_key or issue_key is required"),
        ({"project_key": "bad key"}, "Invalid project key format: 'BAD KEY'"),
        ({"project_key": "1"}, "Invalid project key format: '1'"),
        ({"issue_key": ""}, "Invalid issue key format: ''"),
        ({"issue_key": "ONE"}, "Invalid issue key format: 'ONE'"),
        ({"issue_key": "ONE-1/x"}, "Invalid issue key format: 'ONE-1/X'"),
        ({"project_key": "ONE", "limit": 0}, "Limit must be between"),
        ({"project_key": "ONE", "limit": 101}, "Limit must be between"),
        ({"project_key": "ONE", "limit": True}, "Limit must be between"),
        ({"project_key": "ONE", "query": ""}, "Query must not be empty"),
        ({"project_key": "ONE", "query": "   "}, "Query must not be empty"),
    ],
    ids=[
        "no-scope",
        "blank-project",
        "project-with-space",
        "numeric-project",
        "empty-issue",
        "issue-without-number",
        "issue-with-path",
        "limit-zero",
        "limit-over-max",
        "limit-bool",
        "empty-query",
        "blank-query",
    ],
)
async def test_search_assignable_users_validation(client_method, kwargs, message):
    method = client_method("search_assignable_users")

    result = await user.search_assignable_users(**kwargs)

    assert result["isError"] is True
    assert result["error"]["code"] == "VALIDATION_ERROR"
    assert message in result["error"]["message"]
    method.assert_not_awaited()


@pytest.mark.parametrize(
    "config_id,used_config", [(None, "default"), ("second", "second")]
)
async def test_search_assignable_users_by_project_forwards(
    client_method, config_id, used_config
):
    method = client_method("search_assignable_users")

    result = await user.search_assignable_users(
        project_key=" one ", query=" alice ", limit=25, config_id=config_id
    )

    assert result == {"success": True}
    assert [config.id for config in method.configs] == [used_config]
    method.assert_awaited_once_with(
        project_key="ONE", issue_key=None, query="alice", max_results=25
    )


async def test_search_assignable_users_issue_key_wins_over_project(client_method):
    method = client_method("search_assignable_users")

    await user.search_assignable_users(project_key="not a key", issue_key=" one-42 ")

    method.assert_awaited_once_with(
        project_key=None, issue_key="ONE-42", query=None, max_results=50
    )
