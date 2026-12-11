"""Annotated parameter types that give the MCP tool schemas their descriptions."""

from typing import Annotated, Any

from pydantic import BeforeValidator, Field

from simple_jira_mcp.utils.validation import (
    MAX_LIMIT,
    MIN_LIMIT,
    BoardType,
    SearchField,
)


def _reject_bool(value: object) -> object:
    """Refuse a boolean where an integer is expected, before it becomes 0 or 1."""
    if isinstance(value, bool):
        raise ValueError("must be an integer, not a boolean")
    return value


ConfigId = Annotated[
    str | None,
    Field(description="Jira instance to use, from list_configs. Omit for the default."),
]
IssueKey = Annotated[str, Field(description="Issue key, e.g. ONE-123.")]

# search_issues
Jql = Annotated[str, Field(description="JQL query with at least one bounding clause.")]
# The validator comes last: placed before Field, it would drop the bounds from
# the JSON schema.
Limit = Annotated[
    int,
    Field(ge=MIN_LIMIT, le=MAX_LIMIT, description="Maximum issues to return."),
    BeforeValidator(_reject_bool),
]
NextPageToken = Annotated[
    str | None,
    Field(description="next_page_token from the previous page of this query."),
]
SearchFields = Annotated[
    list[SearchField] | None,
    Field(
        description=(
            "Fields to return, at least one. Default: summary, status, "
            "assignee, priority, updated, created, labels, issuetype."
        )
    ),
]

# get_issue
IncludeComments = Annotated[bool, Field(description="Include the issue's comments.")]
IncludeAttachments = Annotated[
    bool, Field(description="Include attachment metadata (IDs, filenames).")
]

# create_issue
ProjectKey = Annotated[str, Field(description="Project key, e.g. ONE.")]
Summary = Annotated[str, Field(description="Issue title, at most 255 characters.")]
IssueType = Annotated[str, Field(description="Issue type name, e.g. Task, Bug, Story.")]
Description = Annotated[
    str | None,
    Field(description="Plain-text description. Blank lines separate paragraphs."),
]
Priority = Annotated[str | None, Field(description="Priority name, e.g. High.")]
Labels = Annotated[list[str] | None, Field(description="Labels to set on the issue.")]
AssigneeAccountId = Annotated[
    str | None, Field(description="Atlassian account ID of the assignee.")
]

# update_issue
NewSummary = Annotated[
    str | None, Field(description="New title, at most 255 characters.")
]
NewLabels = Annotated[
    list[str] | None,
    Field(description="Labels that replace the current ones. [] removes all."),
]
UpdateFields = Annotated[
    dict[str, Any] | None,
    Field(
        description=(
            "Other fields in Jira REST format, keyed by field ID. A null value "
            "clears the field."
        )
    ),
]

# delete_issue
DeleteSubtasks = Annotated[bool, Field(description="Also delete the issue's subtasks.")]

# transition_issue
Transition = Annotated[
    str, Field(description="Transition ID, transition name, or target status name.")
]
TransitionComment = Annotated[
    str | None, Field(description="Plain-text comment to add with the transition.")
]
Resolution = Annotated[str | None, Field(description="Resolution name, e.g. Fixed.")]
TransitionFields = Annotated[
    dict[str, Any] | None,
    Field(
        description=(
            "Transition-screen fields in Jira REST format, keyed by field ID "
            "as returned by get_transitions."
        )
    ),
]

# add_comment
CommentBody = Annotated[
    str, Field(description="Plain-text comment. Blank lines separate paragraphs.")
]

# download_attachment
AttachmentId = Annotated[
    str, Field(description="Numeric attachment ID from get_issue.")
]
OutputDir = Annotated[
    str | None,
    Field(
        description=(
            "Existing directory to save into. The file is saved in an "
            "<issue_key>/ subdirectory. Default: the server's working directory."
        )
    ),
]

# list_sprints
SprintProjectKey = Annotated[
    str | None,
    Field(description="Project key, e.g. ONE. Lists sprints of all its boards."),
]
BoardId = Annotated[
    int | None,
    BeforeValidator(_reject_bool),
    Field(description="Board ID. Takes precedence over project_key."),
]
SprintStates = Annotated[
    str,
    Field(description="Comma-separated sprint states: active, future, closed."),
]

# move_issues_to_sprint
SprintId = Annotated[
    int,
    BeforeValidator(_reject_bool),
    Field(description="Sprint ID from list_sprints."),
]
IssueKeys = Annotated[
    list[str], Field(description='Issue keys to move, e.g. ["ONE-1", "ONE-2"].')
]

# search_assignable_users & assign_issue
UserProjectKey = Annotated[
    str | None,
    Field(description="Project key, e.g. ONE. Lists users assignable in this project."),
]
UserIssueKey = Annotated[
    str | None,
    Field(description="Issue key, e.g. ONE-123. Takes precedence over project_key."),
]
UserQuery = Annotated[
    str | None,
    Field(description="Filter users by display name or email prefix."),
]
UserLimit = Annotated[
    int,
    Field(ge=MIN_LIMIT, le=MAX_LIMIT, description="Maximum users to return."),
    BeforeValidator(_reject_bool),
]
AssignAccountId = Annotated[
    str | None,
    Field(
        description=(
            "Atlassian account ID from search_assignable_users or get_current_user. "
            "Omit or pass null to unassign."
        )
    ),
]

# list_boards
BoardProjectKey = Annotated[
    str | None,
    Field(description="Filter boards to a project key, e.g. ONE."),
]
BoardTypeFilter = Annotated[
    BoardType | None,
    Field(description="Filter boards by type: scrum, kanban, or simple."),
]

# create_sprint, update_sprint, start_sprint
RequiredBoardId = Annotated[
    int,
    BeforeValidator(_reject_bool),
    Field(description="Board ID from list_boards."),
]
SprintName = Annotated[str, Field(description="Sprint name, e.g. Sprint 12.")]
NewSprintName = Annotated[str | None, Field(description="New sprint name.")]
SprintStartDate = Annotated[
    str | None,
    Field(description="ISO 8601 datetime with timezone, e.g. 2026-06-01T09:00:00Z."),
]
SprintEndDate = Annotated[
    str | None,
    Field(description="ISO 8601 datetime with timezone, e.g. 2026-06-15T17:00:00Z."),
]
SprintGoal = Annotated[str | None, Field(description="Sprint goal text.")]

# move_issues_to_backlog
BacklogIssueKeys = Annotated[
    list[str],
    Field(description='Issue keys to move to the backlog, e.g. ["ONE-1", "ONE-2"].'),
]
