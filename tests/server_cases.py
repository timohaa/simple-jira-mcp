"""Expected schemas and call forwarding for every tool, used by the server tests."""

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

# (tool name, arguments, expected positional args, expected keyword args)
CALLS = [
    ("list_configs", {}, (), {}),
    (
        "search_issues",
        {
            "jql": "project = ONE",
            "config_id": "work",
            "limit": 10,
            "next_page_token": "tok",
            "fields": ["summary"],
        },
        ("project = ONE",),
        {
            "config_id": "work",
            "limit": 10,
            "next_page_token": "tok",
            "fields": ["summary"],
        },
    ),
    (
        "search_issues",
        {"jql": "project = ONE"},
        ("project = ONE",),
        {"config_id": None, "limit": 50, "next_page_token": None, "fields": None},
    ),
    (
        "get_issue",
        {"issue_key": "ONE-123", "config_id": "work", "include_comments": False},
        ("ONE-123",),
        {"config_id": "work", "include_comments": False, "include_attachments": True},
    ),
    (
        "create_issue",
        {
            "project_key": "ONE",
            "summary": "Title",
            "issue_type": "Bug",
            "description": "Body",
            "priority": "High",
            "labels": ["a"],
            "assignee_account_id": "acc",
            "config_id": "work",
        },
        ("ONE", "Title"),
        {
            "issue_type": "Bug",
            "description": "Body",
            "priority": "High",
            "labels": ["a"],
            "assignee_account_id": "acc",
            "config_id": "work",
        },
    ),
    (
        "update_issue",
        {
            "issue_key": "ONE-123",
            "summary": "Title",
            "description": "Body",
            "priority": "High",
            "labels": [],
            "assignee_account_id": "acc",
            "fields": {"duedate": None},
            "config_id": "work",
        },
        ("ONE-123",),
        {
            "summary": "Title",
            "description": "Body",
            "priority": "High",
            "labels": [],
            "assignee_account_id": "acc",
            "fields": {"duedate": None},
            "config_id": "work",
        },
    ),
    (
        "assign_issue",
        {"issue_key": "ONE-123", "assignee_account_id": "acc", "config_id": "work"},
        ("ONE-123",),
        {"assignee_account_id": "acc", "config_id": "work"},
    ),
    (
        "assign_issue",
        {"issue_key": "ONE-123"},
        ("ONE-123",),
        {"assignee_account_id": None, "config_id": None},
    ),
    (
        "delete_issue",
        {"issue_key": "ONE-123", "delete_subtasks": True, "config_id": "work"},
        ("ONE-123",),
        {"delete_subtasks": True, "config_id": "work"},
    ),
    (
        "delete_issue",
        {"issue_key": "ONE-123"},
        ("ONE-123",),
        {"delete_subtasks": False, "config_id": None},
    ),
    (
        "get_current_user",
        {"config_id": "work"},
        (),
        {"config_id": "work"},
    ),
    (
        "search_assignable_users",
        {
            "project_key": "ONE",
            "issue_key": "ONE-1",
            "query": "alice",
            "limit": 10,
            "config_id": "work",
        },
        (),
        {
            "project_key": "ONE",
            "issue_key": "ONE-1",
            "query": "alice",
            "limit": 10,
            "config_id": "work",
        },
    ),
    (
        "search_assignable_users",
        {"project_key": "ONE"},
        (),
        {
            "project_key": "ONE",
            "issue_key": None,
            "query": None,
            "limit": 50,
            "config_id": None,
        },
    ),
    (
        "get_transitions",
        {"issue_key": "ONE-123", "config_id": "work"},
        ("ONE-123",),
        {"config_id": "work"},
    ),
    (
        "transition_issue",
        {
            "issue_key": "ONE-123",
            "transition": "Done",
            "comment": "Completed yesterday",
            "resolution": "Fixed",
            "fields": {"customfield_1": "Done"},
            "config_id": "work",
        },
        ("ONE-123", "Done"),
        {
            "comment": "Completed yesterday",
            "resolution": "Fixed",
            "fields": {"customfield_1": "Done"},
            "config_id": "work",
        },
    ),
    (
        "add_comment",
        {"issue_key": "ONE-123", "body": "Comment", "config_id": "work"},
        ("ONE-123", "Comment"),
        {"config_id": "work"},
    ),
    (
        "list_boards",
        {"project_key": "ONE", "board_type": "scrum", "config_id": "work"},
        (),
        {"project_key": "ONE", "board_type": "scrum", "config_id": "work"},
    ),
    (
        "list_boards",
        {},
        (),
        {"project_key": None, "board_type": None, "config_id": None},
    ),
    (
        "list_sprints",
        {"project_key": "ONE", "board_id": 3, "state": "closed", "config_id": "work"},
        (),
        {"project_key": "ONE", "board_id": 3, "state": "closed", "config_id": "work"},
    ),
    (
        "list_sprints",
        {"project_key": "ONE"},
        (),
        {
            "project_key": "ONE",
            "board_id": None,
            "state": "active,future",
            "config_id": None,
        },
    ),
    (
        "create_sprint",
        {
            "board_id": 2,
            "name": "Sprint 1",
            "start_date": "2026-06-01T09:00:00Z",
            "end_date": "2026-06-15T17:00:00Z",
            "goal": "Ship v1",
            "config_id": "work",
        },
        (2, "Sprint 1"),
        {
            "start_date": "2026-06-01T09:00:00Z",
            "end_date": "2026-06-15T17:00:00Z",
            "goal": "Ship v1",
            "config_id": "work",
        },
    ),
    (
        "update_sprint",
        {
            "sprint_id": 7,
            "name": "Sprint 1b",
            "start_date": "2026-06-02T09:00:00Z",
            "end_date": "2026-06-16T17:00:00Z",
            "goal": "Updated",
            "config_id": "work",
        },
        (7,),
        {
            "name": "Sprint 1b",
            "start_date": "2026-06-02T09:00:00Z",
            "end_date": "2026-06-16T17:00:00Z",
            "goal": "Updated",
            "config_id": "work",
        },
    ),
    (
        "start_sprint",
        {
            "sprint_id": 7,
            "start_date": "2026-06-01T09:00:00Z",
            "end_date": "2026-06-15T17:00:00Z",
            "goal": "Go",
            "config_id": "work",
        },
        (7,),
        {
            "start_date": "2026-06-01T09:00:00Z",
            "end_date": "2026-06-15T17:00:00Z",
            "goal": "Go",
            "config_id": "work",
        },
    ),
    (
        "close_sprint",
        {"sprint_id": 7, "config_id": "work"},
        (7,),
        {"config_id": "work"},
    ),
    (
        "move_issues_to_sprint",
        {"sprint_id": 7, "issue_keys": ["ONE-1"], "config_id": "work"},
        (7, ["ONE-1"]),
        {"config_id": "work"},
    ),
    (
        "move_issues_to_backlog",
        {"issue_keys": ["ONE-1", "ONE-2"], "config_id": "work"},
        (["ONE-1", "ONE-2"],),
        {"config_id": "work"},
    ),
    (
        "download_attachment",
        {
            "issue_key": "ONE-123",
            "attachment_id": "42",
            "output_dir": "out",
            "config_id": "work",
        },
        ("ONE-123", "42"),
        {"output_dir": "out", "config_id": "work"},
    ),
]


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
