"""Tool invocation logs identify the requested Jira instance."""

import logging

from simple_jira_mcp.app import log_call


def test_empty_config_id_is_logged_as_supplied(caplog):
    with caplog.at_level(logging.INFO):
        log_call("delete_issue", config_id="")

    assert caplog.messages == ["delete_issue invoked (config_id=)"]
