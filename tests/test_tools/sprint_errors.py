"""Validation messages and assertion shared by the sprint tool tests."""

POSITIVE_BOARD = "board_id must be a positive integer"
POSITIVE_SPRINT = "sprint_id must be a positive integer"


def assert_validation_error(result, message):
    """Assert the result is a validation error whose message contains message."""
    assert result["isError"] is True
    assert result["error"]["code"] == "VALIDATION_ERROR"
    assert message in result["error"]["message"]
