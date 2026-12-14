"""Tests for get_issue tool validation, config selection and forwarding."""

import pytest

from simple_jira_mcp.tools.issue import get_issue


class TestGetIssueValidation:
    @pytest.mark.parametrize(
        "issue_key,message",
        [
            ("", "Issue key is required"),
            ("   ", "Issue key is required"),
            (
                "invalid",
                "Invalid issue key format: 'INVALID'. Expected format: PROJECT-123",
            ),
        ],
        ids=["empty", "whitespace", "bad-format"],
    )
    async def test_invalid_issue_key_returns_error(
        self, client_method, issue_key, message
    ):
        method = client_method("get_issue")

        result = await get_issue(issue_key)

        assert result == {
            "isError": True,
            "error": {"code": "VALIDATION_ERROR", "message": message},
        }
        method.assert_not_awaited()

    @pytest.mark.parametrize(
        "config_id,fixture_name",
        [(None, "clean_config"), ("unknown", "mock_config")],
        ids=["no-configs", "unknown-id"],
    )
    async def test_config_errors(self, request, config_id, fixture_name):
        request.getfixturevalue(fixture_name)

        result = await get_issue("ONE-123", config_id=config_id)

        assert result["isError"] is True
        assert result["error"]["code"] == "CONFIG_NOT_FOUND"


class TestGetIssueForwarding:
    @pytest.mark.parametrize(
        "kwargs,comments,attachments",
        [
            ({}, True, True),
            ({"include_comments": False}, False, True),
            ({"include_attachments": False}, True, False),
        ],
        ids=["defaults", "no-comments", "no-attachments"],
    )
    async def test_forwards_normalized_key_and_flags(
        self, client_method, kwargs, comments, attachments
    ):
        method = client_method("get_issue")

        result = await get_issue(" one-123 ", **kwargs)

        assert result == {"success": True}
        assert [config.id for config in method.configs] == ["default"]
        method.assert_awaited_once_with(
            "ONE-123", include_comments=comments, include_attachments=attachments
        )
