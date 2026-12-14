"""Tests for issue workflow tool validation and config selection."""

import pytest

from simple_jira_mcp.tools import workflow

TOOL_ARGUMENTS = [
    ("get_transitions", {}),
    ("transition_issue", {"transition": "Done"}),
    ("add_comment", {"body": "Comment"}),
]


pytestmark = pytest.mark.usefixtures("clean_config")


@pytest.mark.parametrize("tool_name,kwargs", TOOL_ARGUMENTS)
@pytest.mark.parametrize("issue_key", ["", "   ", "invalid", "ONE-1/comment"])
async def test_issue_key_validation(tool_name, kwargs, issue_key):
    result = await getattr(workflow, tool_name)(issue_key, **kwargs)

    assert result["isError"] is True
    assert result["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("tool_name,kwargs", TOOL_ARGUMENTS)
async def test_missing_config(tool_name, kwargs):
    result = await getattr(workflow, tool_name)("ONE-123", **kwargs)

    assert result["error"]["code"] == "CONFIG_NOT_FOUND"
    assert result["error"]["message"] == "No configuration available"


@pytest.mark.parametrize("tool_name,kwargs", TOOL_ARGUMENTS)
async def test_unknown_config(two_configs, tool_name, kwargs):
    result = await getattr(workflow, tool_name)(
        "ONE-123", config_id="unknown", **kwargs
    )

    assert result["error"]["code"] == "CONFIG_NOT_FOUND"
    assert "unknown" in result["error"]["message"]


@pytest.mark.parametrize("tool_name,kwargs", TOOL_ARGUMENTS)
@pytest.mark.parametrize(
    "config_id,used_config", [(None, "default"), ("second", "second")]
)
async def test_config_and_key_normalization(
    client_method, tool_name, kwargs, config_id, used_config
):
    method = client_method(tool_name)

    result = await getattr(workflow, tool_name)(
        " one-123 ", config_id=config_id, **kwargs
    )

    assert result == {"success": True}
    assert [config.id for config in method.configs] == [used_config]
    assert method.await_args.args[0] == "ONE-123"


@pytest.mark.parametrize(
    "kwargs,message",
    [
        ({"transition": ""}, "Transition is required"),
        ({"transition": "   "}, "Transition is required"),
        ({"comment": ""}, "Comment must not be empty"),
        ({"comment": "  "}, "Comment must not be empty"),
        ({"resolution": ""}, "Resolution must not be empty"),
        ({"resolution": "  "}, "Resolution must not be empty"),
    ],
)
async def test_transition_input_validation(client_method, kwargs, message):
    method = client_method("transition_issue")
    result = await workflow.transition_issue(
        "ONE-123", **{"transition": "Done", **kwargs}
    )

    assert result["error"]["code"] == "VALIDATION_ERROR"
    assert result["error"]["message"] == message
    method.assert_not_awaited()


@pytest.mark.parametrize("body", ["", "   ", "\n\n"])
async def test_comment_body_required(client_method, body):
    method = client_method("add_comment")
    result = await workflow.add_comment("ONE-123", body)

    assert result["error"]["code"] == "VALIDATION_ERROR"
    method.assert_not_awaited()


async def test_transition_forwards_options(client_method):
    response = {"key": "ONE-123", "status": "Done", "resolution": "Fixed"}
    method = client_method("transition_issue")
    method.return_value = response
    result = await workflow.transition_issue(
        "ONE-123", "Done", "Completed on 2026-09-30", "Fixed", {"customfield_1": "Done"}
    )

    assert result == response
    method.assert_awaited_once_with(
        "ONE-123",
        "Done",
        comment="Completed on 2026-09-30",
        resolution="Fixed",
        fields={"customfield_1": "Done"},
    )


async def test_comment_tool_integration(two_configs, replay):
    jira = replay("add_comment")

    result = await workflow.add_comment(
        " one-1 ", "First line\nSecond line", config_id="second"
    )

    assert jira.requests[0].url.host == "second.atlassian.net"
    assert jira.requests[0].url.path == "/rest/api/3/issue/ONE-1/comment"
    assert result == {"id": "10014", "created": "2026-12-14T12:33:21.149+0200"}
