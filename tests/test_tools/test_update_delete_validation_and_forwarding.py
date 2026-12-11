"""Tests for update_issue and delete_issue tool validation and config selection."""

import pytest

from simple_jira_mcp.jira.client import UpdateIssueParams
from simple_jira_mcp.tools import edit

TOOL_ARGUMENTS = [
    ("update_issue", {"summary": "Title"}),
    ("assign_issue", {"assignee_account_id": "account-1"}),
    ("delete_issue", {}),
]


pytestmark = pytest.mark.usefixtures("clean_config")


@pytest.mark.parametrize("tool_name,kwargs", TOOL_ARGUMENTS)
@pytest.mark.parametrize("issue_key", ["", "   ", "invalid", "ONE-1/comment"])
async def test_issue_key_validation(two_configs, tool_name, kwargs, issue_key):
    result = await getattr(edit, tool_name)(issue_key, **kwargs)

    assert result["isError"] is True
    assert result["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("tool_name,kwargs", TOOL_ARGUMENTS)
async def test_missing_config(tool_name, kwargs):
    result = await getattr(edit, tool_name)("ONE-123", **kwargs)

    assert result["error"]["code"] == "CONFIG_NOT_FOUND"
    assert result["error"]["message"] == "No configuration available"


@pytest.mark.parametrize("tool_name,kwargs", TOOL_ARGUMENTS)
async def test_unknown_config(two_configs, tool_name, kwargs):
    result = await getattr(edit, tool_name)("ONE-123", config_id="unknown", **kwargs)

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

    result = await getattr(edit, tool_name)(" one-123 ", config_id=config_id, **kwargs)

    assert result == {"success": True}
    assert [config.id for config in method.configs] == [used_config]
    assert method.await_args.args[0] == "ONE-123"


async def test_update_issue_forwards_params(client_method):
    method = client_method("update_issue")

    await edit.update_issue(
        "ONE-123",
        summary="  Title  ",
        description="",
        priority=" High ",
        labels=[],
        assignee_account_id=" acc ",
        fields={"duedate": None},
    )

    method.assert_awaited_once_with(
        "ONE-123",
        UpdateIssueParams(
            summary="Title",
            description="",
            priority="High",
            labels=[],
            assignee_account_id="acc",
            fields={"duedate": None},
        ),
    )


async def test_update_issue_unassigns_with_null_field(client_method):
    method = client_method("update_issue")

    await edit.update_issue("ONE-123", fields={"assignee": None})

    method.assert_awaited_once_with(
        "ONE-123", UpdateIssueParams(fields={"assignee": None})
    )


@pytest.mark.parametrize(
    "kwargs,message",
    [
        ({"summary": ""}, "Summary must not be empty"),
        ({"summary": "   "}, "Summary must not be empty"),
        ({"summary": "x" * 256}, "Summary exceeds maximum length of 255 characters"),
        ({"priority": " "}, "Priority must not be empty"),
        ({"assignee_account_id": ""}, "Assignee account ID must not be empty"),
    ],
)
async def test_update_issue_validation(client_method, kwargs, message):
    method = client_method("update_issue")

    result = await edit.update_issue("ONE-123", **kwargs)

    assert result["error"]["code"] == "VALIDATION_ERROR"
    assert message in result["error"]["message"]
    method.assert_not_awaited()


async def test_update_issue_without_changes(two_configs, replay):
    jira = replay("update_issue")

    result = await edit.update_issue("ONE-123")

    assert result["error"] == {
        "code": "VALIDATION_ERROR",
        "message": "No fields to update",
    }
    assert jira.requests == []


@pytest.mark.parametrize("delete_subtasks", [False, True])
async def test_delete_issue_forwards_subtask_flag(client_method, delete_subtasks):
    method = client_method("delete_issue")

    await edit.delete_issue("ONE-123", delete_subtasks=delete_subtasks)

    method.assert_awaited_once_with("ONE-123", delete_subtasks=delete_subtasks)


@pytest.mark.parametrize("account_id,expected", [(" acc ", "acc"), (None, None)])
async def test_assign_issue_forwards_account_or_unassign(
    client_method, account_id, expected
):
    method = client_method("assign_issue")

    await edit.assign_issue(" one-123 ", assignee_account_id=account_id)

    method.assert_awaited_once_with("ONE-123", expected)


@pytest.mark.parametrize("account_id", ["", "   "])
async def test_assign_issue_rejects_blank_account_id(client_method, account_id):
    method = client_method("assign_issue")

    result = await edit.assign_issue("ONE-123", assignee_account_id=account_id)

    assert result["error"]["code"] == "VALIDATION_ERROR"
    assert "Omit or pass null to unassign" in result["error"]["message"]
    method.assert_not_awaited()
