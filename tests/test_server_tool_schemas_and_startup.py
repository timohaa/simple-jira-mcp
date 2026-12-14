"""Tests for the tools exposed through the MCP server layer."""

import json
import logging
from unittest.mock import AsyncMock

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from simple_jira_mcp import app, server, sprint_tools, write_tools
from simple_jira_mcp.config import reset_config_state
from tests.server_calls import CALLS
from tests.server_cases import (
    DESTRUCTIVE_TOOLS,
    NON_IDEMPOTENT_DESTRUCTIVE_TOOLS,
    READ_ONLY_TOOLS,
    SCHEMAS,
    SPRINT_WRITE_TOOLS,
)


async def test_tool_schemas():
    tools = {tool.name: tool for tool in await server.mcp.list_tools()}
    assert set(tools) == set(SCHEMAS)
    for name, (properties, required) in SCHEMAS.items():
        schema = tools[name].input_schema
        assert set(schema["properties"]) == properties
        assert set(schema.get("required", [])) == required
        assert all("description" in prop for prop in schema["properties"].values())
        assert schema["additionalProperties"] is False
        assert tools[name].title


async def test_tool_annotations():
    for tool in await server.mcp.list_tools():
        read_only = tool.name in READ_ONLY_TOOLS
        assert tool.annotations.read_only_hint is read_only
        if not read_only:
            destructive = tool.name in DESTRUCTIVE_TOOLS
            assert tool.annotations.destructive_hint is destructive
            idempotent = destructive and (
                tool.name not in NON_IDEMPOTENT_DESTRUCTIVE_TOOLS
            )
            assert tool.annotations.idempotent_hint is idempotent
        assert tool.annotations.open_world_hint is (tool.name != "list_configs")


async def test_search_schema_constraints():
    tools = {tool.name: tool for tool in await server.mcp.list_tools()}
    properties = tools["search_issues"].input_schema["properties"]

    assert properties["limit"]["minimum"] == 1
    assert properties["limit"]["maximum"] == 100
    field_enum = properties["fields"]["anyOf"][0]["items"]["enum"]
    assert sorted(field_enum) == [
        "assignee",
        "attachment",
        "comment",
        "created",
        "description",
        "issuetype",
        "labels",
        "priority",
        "project",
        "reporter",
        "resolution",
        "status",
        "summary",
        "updated",
    ]


@pytest.mark.parametrize(
    ("module", "method_name", "tool_name", "arguments"),
    [
        (
            server,
            "_search_issues",
            "search_issues",
            {"jql": "project = ONE", "limit": 0},
        ),
        (
            server,
            "_search_issues",
            "search_issues",
            {"jql": "project = ONE", "limit": 101},
        ),
        (
            server,
            "_search_issues",
            "search_issues",
            {"jql": "project = ONE", "limit": True},
        ),
        (
            server,
            "_search_issues",
            "search_issues",
            {"jql": "project = ONE", "fields": ["bogus"]},
        ),
        (server, "_search_issues", "search_issues", {}),
        (server, "_list_sprints", "list_sprints", {"board_id": True}),
        (
            server,
            "_search_assignable_users",
            "search_assignable_users",
            {"project_key": "ONE", "limit": 0},
        ),
        (
            server,
            "_search_assignable_users",
            "search_assignable_users",
            {"project_key": "ONE", "limit": True},
        ),
        (
            server,
            "_list_boards",
            "list_boards",
            {"board_type": "bogus"},
        ),
        (
            sprint_tools,
            "_create_sprint",
            "create_sprint",
            {"board_id": True, "name": "Sprint 1"},
        ),
        (
            sprint_tools,
            "_update_sprint",
            "update_sprint",
            {"sprint_id": True, "name": "Sprint 1"},
        ),
        (
            sprint_tools,
            "_start_sprint",
            "start_sprint",
            {"sprint_id": True},
        ),
        (
            sprint_tools,
            "_close_sprint",
            "close_sprint",
            {"sprint_id": True},
        ),
        (
            sprint_tools,
            "_move_issues_to_sprint",
            "move_issues_to_sprint",
            {"sprint_id": True, "issue_keys": ["ONE-1"]},
        ),
    ],
    ids=[
        "search-limit-0",
        "search-limit-101",
        "search-boolean-limit",
        "search-unknown-field",
        "search-missing-jql",
        "list-sprints-boolean-board-id",
        "users-limit-0",
        "users-boolean-limit",
        "boards-invalid-type",
        "create-sprint-boolean-board-id",
        "update-sprint-boolean-sprint-id",
        "start-sprint-boolean-sprint-id",
        "close-sprint-boolean-sprint-id",
        "move-boolean-sprint-id",
    ],
)
async def test_schema_violations_are_rejected(
    monkeypatch, module, method_name, tool_name, arguments
):
    method = AsyncMock()
    monkeypatch.setattr(module, method_name, method)

    with pytest.raises(ToolError):
        await server.mcp.call_tool(tool_name, arguments)

    method.assert_not_awaited()


def _tool_module(tool_name):
    if tool_name in READ_ONLY_TOOLS:
        return server
    if tool_name in SPRINT_WRITE_TOOLS:
        return sprint_tools
    return write_tools


# One valid call per tool, so only the unknown argument can cause the rejection.
VALID_CALLS = {name: arguments for name, arguments, _, _ in reversed(CALLS)}


@pytest.mark.parametrize("tool_name", sorted(SCHEMAS))
async def test_unknown_arguments_are_rejected(monkeypatch, tool_name):
    method = AsyncMock(return_value={"status": "Done"})
    monkeypatch.setattr(_tool_module(tool_name), f"_{tool_name}", method)
    arguments = VALID_CALLS[tool_name]
    await server.mcp.call_tool(tool_name, arguments)
    method.assert_awaited_once()
    method.reset_mock()

    with pytest.raises(ToolError, match="max_results"):
        await server.mcp.call_tool(tool_name, {**arguments, "max_results": 5})

    method.assert_not_awaited()


def test_server_instructions():
    assert "list_configs" in server.mcp.instructions


async def test_transition_issue_description():
    tools = {tool.name: tool for tool in await server.mcp.list_tools()}
    description = tools["transition_issue"].description
    assert "resolutiondate" in description
    assert "API cannot edit it" in description
    assert "actual completion date in the comment" in description


@pytest.mark.parametrize("tool_name,arguments,expected_args,expected_kwargs", CALLS)
@pytest.mark.parametrize("is_error", [False, True])
async def test_mcp_calls(
    monkeypatch, capsys, tool_name, arguments, expected_args, expected_kwargs, is_error
):
    response = (
        {"isError": True, "error": {"code": "JIRA_ERROR", "message": "Failed"}}
        if is_error
        else {"status": "Done"}
    )
    method = AsyncMock(return_value=response)
    monkeypatch.setattr(_tool_module(tool_name), f"_{tool_name}", method)

    result = await server.mcp.call_tool(tool_name, arguments)

    method.assert_awaited_once_with(*expected_args, **expected_kwargs)
    assert result.is_error is is_error
    assert result.structured_content == response
    assert json.loads(result.content[0].text) == response
    assert capsys.readouterr().out == ""


async def test_lifespan_closes_pooled_clients(monkeypatch):
    close = AsyncMock()
    monkeypatch.setattr(app, "close_clients", close)

    async with app.lifespan(server.mcp):
        close.assert_not_awaited()

    close.assert_awaited_once()


@pytest.fixture
def restore_root_logging(monkeypatch):
    """main() replaces the root handlers; put pytest's back afterwards."""
    root = logging.getLogger()
    monkeypatch.setattr(root, "handlers", root.handlers[:])
    monkeypatch.setattr(root, "level", root.level)


@pytest.mark.usefixtures("restore_root_logging")
async def test_main_exits_without_config(monkeypatch):
    monkeypatch.delenv("JIRA_CONFIG_JSON", raising=False)

    with pytest.raises(SystemExit) as exc_info:
        await server.main()

    assert exc_info.value.code == 1


@pytest.mark.usefixtures("restore_root_logging")
async def test_main_runs_stdio_with_stderr_logging(monkeypatch, capsys):
    monkeypatch.setenv(
        "JIRA_CONFIG_JSON",
        json.dumps(
            [{"id": "a", "url": "https://a.atlassian.net", "email": "e", "token": "t"}]
        ),
    )
    run_stdio = AsyncMock()
    monkeypatch.setattr(server.mcp, "run_stdio_async", run_stdio)

    try:
        await server.main()
    finally:
        reset_config_state()

    run_stdio.assert_awaited_once()
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Starting Jira MCP server" in captured.err
