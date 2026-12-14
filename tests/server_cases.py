"""Expected schemas and tool annotations, used by the server tests.

Call forwarding cases live in `tests/server_calls.py`.
"""

# tool name -> (all properties, required properties)
SCHEMAS = {
    "list_configs": (set(), set()),
    "search_issues": (
        {"jql", "config_id", "limit", "next_page_token", "fields"},
        {"jql"},
    ),
    "get_issue": (
        {"issue_key", "config_id", "include_comments", "include_attachments"},
        {"issue_key"},
    ),
    "create_issue": (
        {
            "project_key",
            "summary",
            "issue_type",
            "description",
            "priority",
            "labels",
            "assignee_account_id",
            "config_id",
        },
        {"project_key", "summary"},
    ),
    "update_issue": (
        {
            "issue_key",
            "summary",
            "description",
            "priority",
            "labels",
            "assignee_account_id",
            "fields",
            "config_id",
        },
        {"issue_key"},
    ),
    "assign_issue": (
        {"issue_key", "assignee_account_id", "config_id"},
        {"issue_key"},
    ),
    "delete_issue": ({"issue_key", "delete_subtasks", "config_id"}, {"issue_key"}),
    "get_current_user": ({"config_id"}, set()),
    "search_assignable_users": (
        {"project_key", "issue_key", "query", "limit", "config_id"},
        set(),
    ),
    "get_transitions": ({"issue_key", "config_id"}, {"issue_key"}),
    "transition_issue": (
        {"issue_key", "transition", "comment", "resolution", "fields", "config_id"},
        {"issue_key", "transition"},
    ),
    "add_comment": ({"issue_key", "body", "config_id"}, {"issue_key", "body"}),
    "list_boards": ({"project_key", "board_type", "config_id"}, set()),
    "list_sprints": (
        {"project_key", "board_id", "state", "config_id"},
        set(),
    ),
    "create_sprint": (
        {"board_id", "name", "start_date", "end_date", "goal", "config_id"},
        {"board_id", "name"},
    ),
    "update_sprint": (
        {"sprint_id", "name", "start_date", "end_date", "goal", "config_id"},
        {"sprint_id"},
    ),
    "start_sprint": (
        {"sprint_id", "start_date", "end_date", "goal", "config_id"},
        {"sprint_id"},
    ),
    "close_sprint": ({"sprint_id", "config_id"}, {"sprint_id"}),
    "move_issues_to_sprint": (
        {"sprint_id", "issue_keys", "config_id"},
        {"sprint_id", "issue_keys"},
    ),
    "move_issues_to_backlog": (
        {"issue_keys", "config_id"},
        {"issue_keys"},
    ),
    "download_attachment": (
        {"issue_key", "attachment_id", "output_dir", "config_id"},
        {"issue_key", "attachment_id"},
    ),
}


READ_ONLY_TOOLS = {
    "list_configs",
    "search_issues",
    "get_issue",
    "get_current_user",
    "search_assignable_users",
    "get_transitions",
    "list_boards",
    "list_sprints",
}
DESTRUCTIVE_TOOLS = {
    "update_issue",
    "assign_issue",
    "delete_issue",
    "transition_issue",
    "update_sprint",
    "close_sprint",
    "move_issues_to_sprint",
    "move_issues_to_backlog",
}
# Destructive tools whose repeat call can change more: another transition may run.
NON_IDEMPOTENT_DESTRUCTIVE_TOOLS = {"transition_issue"}
SPRINT_WRITE_TOOLS = {
    "create_sprint",
    "update_sprint",
    "start_sprint",
    "close_sprint",
    "move_issues_to_sprint",
    "move_issues_to_backlog",
}
