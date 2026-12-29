# API Reference

Use this reference for tool inputs, outputs, errors, and JQL examples.

## Results and Errors

Every tool returns a JSON object, as both text content and structured
content. A failed call sets the MCP result's `isError` flag and returns:

```json
{"isError": true, "error": {"code": "ISSUE_NOT_FOUND", "message": "Issue not found"}}
```

The MCP SDK rejects arguments that violate a tool's input schema before the
tool runs. Examples include missing required arguments, unknown arguments,
wrong types, `limit` outside 1-100, and `fields` values outside the
allowlist. These
results set `isError` and contain the SDK's plain-text validation message.

When Jira rejects a request with 400, the message lists every field error as
`field: message` and then each distinct `errorMessages` entry. An
`INVALID_ISSUE_TYPE` or `INVALID_PRIORITY` message appends the remaining errors
as `Other errors: ...`.

Tool annotations: `list_configs`, `search_issues`, `get_issue`,
`get_transitions`, `get_current_user`, `search_assignable_users`, `list_boards`,
and `list_sprints` are marked read-only. `update_issue`, `assign_issue`,
`delete_issue`, `update_sprint`, `close_sprint`, `move_issues_to_sprint`, and
`move_issues_to_backlog` are marked destructive and idempotent.
`transition_issue` is marked destructive and non-idempotent, because it
overwrites the status and a repeat call can run another transition. The other
five are marked non-destructive and non-idempotent.
Repeating an idempotent call leaves Jira in the same state. For example,
repeating `delete_issue` leaves the issue deleted and returns
`ISSUE_NOT_FOUND`.

## Tools

### list_configs

- Purpose: List configured Jira instances.
- Returns: `{"configs": [{"id": str, "url": str, "default": bool,
  "timeout": float}, ...]}`. Credentials are never included.
- Errors: none. With no configs loaded, this tool returns `{"configs": []}`.
  The server exits at startup if `JIRA_CONFIG_JSON` is unset, malformed, or
  empty.

### search_issues

- Purpose: Run bounded JQL queries (semicolon and newline are rejected).
- Inputs: `jql` (required, must include a bounding clause — see Validation
  Notes; scoping to a project is *not* required), `config_id` (optional),
  `limit` 1-100 (default 50), `next_page_token` (cursor pagination),
  `fields` (optional allowlist, forwarded to Jira as the requested fields).
  Pagination is cursor-based via `next_page_token` (Jira API v3 does not
  support offset pagination).
- Allowed `fields` values: `summary`, `status`, `assignee`, `reporter`,
  `priority`, `resolution`, `issuetype`, `labels`, `created`, `updated`,
  `description`, `comment`, `attachment`, `project`. The input schema lists
  these as an enum and rejects other values. Every issue includes `key`,
  which cannot be selected through `fields`. When `fields` is omitted, the
  default set is `summary`, `status`, `assignee`, `priority`, `updated`, `created`,
  `labels`, `issuetype`.
- Returns: `{"issues": [...], "is_last": bool, "next_page_token": str?}`.
  The Jira `/search/jql` endpoint provides no total count; use `is_last` /
  `next_page_token` to paginate.
  Each issue contains `key`, `url`, and only the requested fields.
  These fields have different output keys:
  `issuetype` → `issue_type`, `comment` → `comments`, `attachment` →
  `attachments`; `project` returns the project key. `comments` and
  `attachments` use the same structure as `get_issue`.
- Errors: `INVALID_JQL`, `UNBOUNDED_QUERY`, `VALIDATION_ERROR`, `AUTH_FAILED`,
  `CONFIG_NOT_FOUND`, `RATE_LIMITED`, `JIRA_ERROR`.

### get_issue

- Purpose: Retrieve a single issue with optional comments and attachments.
- Inputs: `issue_key` (PROJECT-123), `config_id` (optional),
  `include_comments` (default true), `include_attachments` (default true).
- Returns: `key`, plain-text summary/description, reporter/assignee, status,
  priority, issue_type, labels, created/updated/resolved dates, `duedate`
  (`YYYY-MM-DD` or null), url, optional `comments`
  (`author`, `created`, `body`) and `attachments` (`id`, `filename`, `size_kb`,
  `mime_type`, `created`). Pass an attachment `id` to `download_attachment`.
- Errors: `ISSUE_NOT_FOUND`, `VALIDATION_ERROR`, `AUTH_FAILED`,
  `CONFIG_NOT_FOUND`, `RATE_LIMITED`, `JIRA_ERROR`.

### create_issue

- Purpose: Create a new issue.
- Inputs: `project_key` (PROJECT), `summary` (<=255 chars), `issue_type`
  (default Task), `description` (plain text, converted to ADF), `priority`,
  `labels`, `assignee_account_id`, `config_id` (optional).
- Returns: `{"key": str, "id": str, "url": str}`.
- Errors: `PROJECT_NOT_FOUND`, `INVALID_ISSUE_TYPE`, `INVALID_PRIORITY`,
  `AUTH_FAILED`, `CONFIG_NOT_FOUND`, `VALIDATION_ERROR`, `RATE_LIMITED`,
  `JIRA_ERROR`. `INVALID_PRIORITY` includes the rejected and allowed names.

### update_issue

- Purpose: Change fields on an existing issue.
- Inputs: `issue_key` (PROJECT-123), `summary` (<=255 chars), `description`
  (plain text, converted to ADF), `priority`, `labels`, `assignee_account_id`,
  `fields` (dict of Jira field IDs to native JSON values), `config_id`. All but
  `issue_key` are optional, and at least one field must be given.
- Behavior: Omitted parameters leave their field unchanged. `labels` replaces
  the current labels, and `[]` removes them all. An empty `description`
  replaces the description with an empty document. Put any other field in
  `fields`. A `null` value there clears the field, for example
  `{"assignee": null}` to unassign. A field given both directly and in
  `fields` returns `VALIDATION_ERROR`. Status cannot be changed here; use
  `transition_issue`.
- Endpoint: `PUT /rest/api/3/issue/{key}`.
- Returns: `{"key": str, "url": str, "updated": [field_id, ...]}`. `updated`
  lists the field IDs sent to Jira, sorted.
- Errors: `ISSUE_NOT_FOUND`, `VALIDATION_ERROR` (including fields Jira rejects),
  `INVALID_PRIORITY`, `AUTH_FAILED`, `CONFIG_NOT_FOUND`, `RATE_LIMITED`,
  `JIRA_ERROR`. `INVALID_PRIORITY` names the rejected `priority` and lists
  allowed names from `GET /rest/api/3/issue/{key}/editmeta`.

Example inputs:

```json
{
  "issue_key": "ONE-123",
  "summary": "Login fails on Safari 18",
  "labels": ["browser", "login"],
  "fields": {"duedate": "2026-11-01", "assignee": null}
}
```

### assign_issue

- Purpose: Assign an issue to a user or unassign it.
- Inputs: `issue_key` (PROJECT-123), `assignee_account_id` (optional Atlassian
  account ID; omit or pass `null` to unassign), `config_id` (optional).
- Behavior: Uses Jira's dedicated assignee endpoint, which requires **Assign
  Issues** permission rather than **Edit Issues** and works even when Assignee
  is absent from the edit screen. Find account IDs with
  `search_assignable_users` or `get_current_user`.
- Endpoint: `PUT /rest/api/3/issue/{key}/assignee` with
  `{"accountId": "<id>" | null}`.
- Returns: `{"key": str, "assignee_account_id": str | null, "url": str}`.
- Errors: `ISSUE_NOT_FOUND`, `VALIDATION_ERROR`, `AUTH_FAILED`,
  `CONFIG_NOT_FOUND`, `RATE_LIMITED`, `JIRA_ERROR`.

### get_current_user

- Purpose: Return the authenticated Jira user's account ID and display name.
- Inputs: `config_id` (optional).
- Endpoint: `GET /rest/api/3/myself`.
- Returns: `{"account_id": str | null, "display_name": str | null,
  "active": bool | null, "account_type": str | null}`.
- Errors: `AUTH_FAILED`, `CONFIG_NOT_FOUND`, `RATE_LIMITED`, `JIRA_ERROR`.

### search_assignable_users

- Purpose: Find users who can be assigned to an issue or project.
- Inputs: `project_key` (PROJECT), `issue_key` (PROJECT-123), `query` (optional
  display name or email prefix filter), `limit` 1-100 (default 50), `config_id`
  (optional). At least one of `project_key` and `issue_key` is required.
  `issue_key` takes precedence over `project_key`.
- Endpoint: `GET /rest/api/3/user/assignable/search`.
- Returns: `{"users": [{"account_id": str | null, "display_name": str | null,
  "active": bool | null, "account_type": str | null}, ...]}`.
- Errors: `VALIDATION_ERROR`, `ISSUE_NOT_FOUND`, `PROJECT_NOT_FOUND`,
  `AUTH_FAILED`, `CONFIG_NOT_FOUND`, `RATE_LIMITED`, `JIRA_ERROR`.

### delete_issue

- Purpose: Permanently delete an issue. Jira cannot restore a deleted issue.
- Inputs: `issue_key` (PROJECT-123), `delete_subtasks` (default false),
  `config_id` (optional).
- Behavior: Deleting an issue with subtasks requires `delete_subtasks: true`;
  otherwise, the tool returns `VALIDATION_ERROR`.
  Deleting an issue that is already deleted returns `ISSUE_NOT_FOUND`.
- Endpoint: `DELETE /rest/api/3/issue/{key}?deleteSubtasks=true|false`.
- Returns: `{"key": str, "deleted": true}`.
- Errors: `ISSUE_NOT_FOUND`, `VALIDATION_ERROR`, `AUTH_FAILED`,
  `CONFIG_NOT_FOUND`, `RATE_LIMITED`, `JIRA_ERROR` (including a missing
  Delete Issues permission, with Jira's message).

### get_transitions

- Purpose: List transitions available to the current user for an issue.
- Inputs: `issue_key` (PROJECT-123), `config_id` (optional).
- Endpoint: `GET /rest/api/3/issue/{key}/transitions?expand=transitions.fields`.
- Returns: `{"transitions": [{"id": str, "name": str, "status": str,
  "fields": {field_id: metadata}}, ...]}`. `status` is the target status name.
  Screen field metadata includes `required`, `name`, `schema`, `operations`,
  and `allowedValues` when supplied by Jira. Required fields have
  `required: true`. Transitions without screen fields return `fields: {}`.
  An issue with no available transitions returns `transitions: []`.
- Errors: `ISSUE_NOT_FOUND`, `VALIDATION_ERROR`, `AUTH_FAILED`,
  `CONFIG_NOT_FOUND`, `RATE_LIMITED`, `JIRA_ERROR`.

### transition_issue

- Purpose: Transition an issue, optionally setting screen fields and adding a
  comment.
- Inputs: `issue_key` (PROJECT-123), `transition` (required string), `comment`
  (optional plain text), `resolution` (optional resolution name), `fields`
  (optional dict of Jira field IDs to native JSON values), `config_id`
  (optional).
- Selection: An exact transition ID takes precedence. Otherwise, match the
  transition name or target status name case-insensitively. Unknown or ambiguous
  names return `VALIDATION_ERROR` with the available IDs, names, and target
  statuses. Use an ID when several transitions lead to the same status.
- Endpoint: Fetch expanded transition metadata, then
  `POST /rest/api/3/issue/{key}/transitions`. The tool converts an optional
  comment to ADF. It includes the comment in `update.comment` when metadata lists
  `comment`. Otherwise, the tool posts it afterwards to
  `POST /rest/api/3/issue/{key}/comment`.
- Fields: `resolution` becomes `fields.resolution: {"name": resolution}`.
  Each supplied field must appear in the selected transition's screen metadata.
  If Jira lists `operations` for a field, the list must include `set`.
  If Jira omits `operations`, the tool assumes the field supports `set`.
  Unsupported fields return `VALIDATION_ERROR` before posting.
  Supply resolution either directly or in `fields`, never both.
  Jira validates required fields, defaults, allowed values, and workflow rules.
  See [Atlassian's transition API](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/#api-rest-api-3-issue-issueidorkey-transitions-post).
- Returns: `{"key": str, "status": str, "resolution": str | null,
  "resolutiondate": str | null}`. After the transition, the tool fetches
  Jira's current `status,resolution,resolutiondate` values.
- Dates: Jira sets `resolutiondate` itself; the API cannot edit it. Attempts to
  supply it in `fields` return `VALIDATION_ERROR`. Record the actual completion
  date in the comment, for example `"Completed on 2026-09-30; verified today."`.
- Errors: `ISSUE_NOT_FOUND`, `VALIDATION_ERROR`, `AUTH_FAILED`,
  `CONFIG_NOT_FOUND`, `RATE_LIMITED`, `JIRA_ERROR`. Errors after a successful
  transition say it succeeded, whether the separate comment or read failed.
  Read the issue before retrying.

Example inputs:

```json
{
  "issue_key": "ONE-123",
  "transition": "Done",
  "comment": "Completed on 2026-09-30; verified today.",
  "resolution": "Fixed"
}
```

### add_comment

- Purpose: Add a comment to an issue.
- Inputs: `issue_key` (PROJECT-123), `body` (required non-empty plain text),
  `config_id` (optional).
- Endpoint: `POST /rest/api/3/issue/{key}/comment` with an ADF `body`.
- Returns: `{"id": str, "created": str}` using Jira's comment ID and timestamp.
- Errors: `ISSUE_NOT_FOUND`, `VALIDATION_ERROR`, `AUTH_FAILED`,
  `CONFIG_NOT_FOUND`, `RATE_LIMITED`, `JIRA_ERROR`.

### list_boards

- Purpose: List Agile boards so you can discover board IDs for `list_sprints`
  and `create_sprint`. Uses the Jira Agile API (`/rest/agile/1.0`).
- Inputs: `project_key` (optional PROJECT filter), `board_type` (optional enum:
  `scrum`, `kanban`, `simple`), `config_id` (optional).
- Endpoint: `GET /rest/agile/1.0/board` paginated via `startAt`/`maxResults`/
  `isLast`.
- Returns: `{"boards": [{"id": int, "name": str | null, "type": str | null,
  "project_key": str | null}, ...]}`.
- Errors: `VALIDATION_ERROR`, `BOARD_NOT_FOUND`, `AUTH_FAILED`,
  `CONFIG_NOT_FOUND`, `RATE_LIMITED`, `JIRA_ERROR`.

### list_sprints

- Purpose: List sprints so issues can be moved into one or sprints can be
  updated, started, or closed. Uses the Jira Agile API (`/rest/agile/1.0`).
- Inputs: `project_key` (PROJECT), `board_id` (positive integer), `state`
  (comma-separated `active`, `future`, `closed`; default `active,future`),
  `config_id` (optional). At least one of `project_key` and `board_id` is
  required. `board_id` takes precedence over `project_key`.
- Endpoints: With `project_key`, `GET /rest/agile/1.0/board?projectKeyOrId=<key>`
  finds the boards. Then `GET /rest/agile/1.0/board/{boardId}/sprint?state=<state>`
  runs for each board. Both follow `startAt`/`maxResults`/`isLast` until the last
  page. Boards that do not support sprints (kanban) are skipped when found
  through `project_key`. With an explicit `board_id`, Jira's rejection is
  returned as `VALIDATION_ERROR`.
- Returns: `{"sprints": [{"id": int, "name": str, "state": str,
  "startDate": str | null, "endDate": str | null, "completeDate": str | null,
  "goal": str | null, "boardId": int, "boardName": str | null}, ...]}`.
  `boardName` is null when `board_id` was given.
- Errors: `VALIDATION_ERROR`, `BOARD_NOT_FOUND`, `AUTH_FAILED`,
  `CONFIG_NOT_FOUND`, `RATE_LIMITED`, `JIRA_ERROR`.

### create_sprint

- Purpose: Create a future sprint on a Scrum or simple board.
- Inputs: `board_id` (required positive integer from `list_boards`), `name`
  (required non-empty string), `start_date` (optional ISO 8601 datetime with
  timezone), `end_date` (optional ISO 8601 datetime with timezone), `goal`
  (optional string), `config_id` (optional).
- Endpoint: `POST /rest/agile/1.0/sprint`.
- Returns: `{"id": int, "name": str, "state": str, "startDate": str | null,
  "endDate": str | null, "completeDate": str | null, "goal": str | null,
  "boardId": int | null}`.
- Errors: `VALIDATION_ERROR` (including boards that do not support sprints),
  `BOARD_NOT_FOUND`, `AUTH_FAILED`, `CONFIG_NOT_FOUND`, `RATE_LIMITED`,
  `JIRA_ERROR`.

### update_sprint

- Purpose: Schedule or edit a sprint's name, dates, and/or goal without
  changing its state.
- Inputs: `sprint_id` (required positive integer), `name` (optional non-empty
  string), `start_date` (optional ISO 8601 datetime with timezone), `end_date`
  (optional ISO 8601 datetime with timezone), `goal` (optional string; `""`
  clears it), `config_id` (optional). At least one of `name`, `start_date`,
  `end_date`, or `goal` is required.
- Behavior: Uses partial update so omitted parameters stay unchanged. Closed
  sprints only allow `name` and `goal` changes.
- Endpoint: `POST /rest/agile/1.0/sprint/{sprintId}`.
- Returns: Same sprint object shape as `create_sprint`.
- Errors: `VALIDATION_ERROR`, `SPRINT_NOT_FOUND`, `AUTH_FAILED`,
  `CONFIG_NOT_FOUND`, `RATE_LIMITED`, `JIRA_ERROR`.

### start_sprint

- Purpose: Start a future sprint by transitioning its state to `active`.
- Inputs: `sprint_id` (required positive integer), `start_date` (optional ISO
  8601 datetime with timezone), `end_date` (optional ISO 8601 datetime with
  timezone), `goal` (optional string), `config_id` (optional).
- Behavior: Jira requires both `startDate` and `endDate` to start a sprint. Set
  them beforehand with `create_sprint` / `update_sprint` or pass them here.
- Endpoint: `POST /rest/agile/1.0/sprint/{sprintId}` with `state: "active"`.
- Returns: Same sprint object shape as `create_sprint`.
- Errors: `VALIDATION_ERROR` (including missing dates or a sprint not in
  `future` state), `SPRINT_NOT_FOUND`, `AUTH_FAILED`, `CONFIG_NOT_FOUND`,
  `RATE_LIMITED`, `JIRA_ERROR`.

### close_sprint

- Purpose: Close an active sprint.
- Inputs: `sprint_id` (required positive integer), `config_id` (optional).
- Behavior: Sets `state` to `closed`. Jira populates `completeDate`
  automatically and moves incomplete issues back to the backlog. Closed sprints
  cannot be reopened. Move incomplete issues to the next sprint with
  `move_issues_to_sprint` if you do not want them left in the backlog.
- Endpoint: `POST /rest/agile/1.0/sprint/{sprintId}` with `{"state": "closed"}`.
- Returns: Same sprint object shape as `create_sprint`.
- Errors: `VALIDATION_ERROR` (including sprints not in `active` state or
  incomplete subtasks blocking completion), `SPRINT_NOT_FOUND`, `AUTH_FAILED`,
  `CONFIG_NOT_FOUND`, `RATE_LIMITED`, `JIRA_ERROR`.

### move_issues_to_sprint

- Purpose: Move issues into a sprint, for example the current one from
  `list_sprints`.
- Inputs: `sprint_id` (positive integer), `issue_keys` (non-empty list of
  PROJECT-123 keys), `config_id` (optional). Keys are trimmed, upper-cased,
  and de-duplicated.
- Endpoint: `POST /rest/agile/1.0/sprint/{sprintId}/issue` with
  `{"issues": [...]}`. Jira accepts 50 issues per request, so longer lists
  are sent in batches of 50 in order.
- Returns: `{"sprint_id": int, "moved": [str, ...]}`.
- Errors: `VALIDATION_ERROR` (including Jira rejections such as a closed
  sprint), `SPRINT_NOT_FOUND`, `AUTH_FAILED`, `CONFIG_NOT_FOUND`,
  `RATE_LIMITED`, `JIRA_ERROR`. If a later batch fails, earlier batches
  stay moved and the error message lists their keys.

Example inputs:

```json
{"sprint_id": 42, "issue_keys": ["ONE-1", "ONE-2"]}
```

### move_issues_to_backlog

- Purpose: Move issues out of future or active sprints back to the backlog.
- Inputs: `issue_keys` (non-empty list of PROJECT-123 keys), `config_id`
  (optional). Keys are trimmed, upper-cased, and de-duplicated.
- Endpoint: `POST /rest/agile/1.0/backlog/issue` with `{"issues": [...]}` in
  batches of 50.
- Returns: `{"moved": [str, ...]}`.
- Errors: `VALIDATION_ERROR`, `ISSUE_NOT_FOUND`, `AUTH_FAILED`,
  `CONFIG_NOT_FOUND`, `RATE_LIMITED`, `JIRA_ERROR`. If a later batch fails,
  earlier batches stay moved and the error message lists their keys.

### download_attachment

- Purpose: Download an attachment to disk.
- Inputs: `issue_key` (PROJECT-123), `attachment_id` (numeric string),
  `output_dir` (must exist when provided, defaults to CWD), `config_id`
  (optional).
- Behavior: Resolves the filename from the issue's attachment metadata, then
  saves to `<output_dir>/<issue_key>/<sanitized filename>`, creating the
  `<issue_key>` subdirectory if needed. If that path already exists, the
  attachment ID is appended to the stem (`log.txt` → `log-10042.txt`) so
  same-named attachments on one issue do not overwrite each other.
  An existing file at the suffixed path is replaced atomically after the
  download completes. If the transfer fails, the existing file stays.
  A symlink at the first path counts as taken. A symlink at the suffixed
  path, or a symlink or non-directory at `<issue_key>`, returns
  `DOWNLOAD_FAILED`.
- Returns: `{"success": true, "filename": str, "path": str, "size_kb": float,
  "mime_type": str}`. `filename` is the saved name: the sanitized name, with
  the attachment ID appended when one was added. `mime_type` comes from the
  download response's `content-type` header.
- The body is streamed to disk in chunks, so memory use does not grow with
  attachment size. There is no size cap. A download that fails partway or
  is cancelled removes its partial file.
- Errors: `ATTACHMENT_NOT_FOUND`, `ISSUE_NOT_FOUND`, `AUTH_FAILED`,
  `CONFIG_NOT_FOUND`, `DOWNLOAD_FAILED`, `VALIDATION_ERROR`, `RATE_LIMITED`,
  `JIRA_ERROR`.

## Error Codes

| Code                   | Description                         |
|------------------------|-------------------------------------|
| `AUTH_FAILED`          | Invalid credentials                 |
| `CONFIG_NOT_FOUND`     | Unknown config_id or missing config |
| `ISSUE_NOT_FOUND`      | Issue key does not exist            |
| `PROJECT_NOT_FOUND`    | Project key does not exist          |
| `BOARD_NOT_FOUND`      | Board ID does not exist             |
| `SPRINT_NOT_FOUND`     | Sprint ID does not exist            |
| `ATTACHMENT_NOT_FOUND` | Attachment ID not found on issue    |
| `INVALID_JQL`          | Malformed JQL                       |
| `UNBOUNDED_QUERY`      | Query lacks required filters        |
| `INVALID_ISSUE_TYPE`   | Issue type not available in project |
| `INVALID_PRIORITY`     | Priority not recognized             |
| `VALIDATION_ERROR`     | Input validation failure            |
| `DOWNLOAD_FAILED`      | Attachment download failed          |
| `RATE_LIMITED`         | Jira API rate limit exceeded        |
| `JIRA_ERROR`           | Unexpected Jira error               |

## Configuration Rules

`JIRA_CONFIG_JSON` is validated at startup; the server exits on any failure.

- `id`, `url`, `email`, and `token` are required strings and must not be
  empty. Surrounding whitespace is trimmed.
- `url` must start with `https://` and include a host. Basic auth over plain
  HTTP would expose the API token.
  A port and path are allowed. A malformed port, embedded credentials,
  whitespace, control characters, a query string, or a fragment is rejected.
- `id` values must be unique.
- `timeout` is optional; see Timeouts.

## Timeouts

- Every Jira request uses the `timeout` of its config, an optional field in
  each `JIRA_CONFIG_JSON` entry. It defaults to `30.0` seconds and must be a
  finite positive number; anything else fails at startup.
- Connect, read, write, and pool each receive the full `timeout` value.
  A request can exceed one `timeout` interval in total.
- The read timeout limits the wait for each chunk of the response body.
  An attachment download can continue while chunks arrive within that limit,
  regardless of its total duration.
- Timeouts return `JIRA_ERROR` from all Jira API tools except
  `download_attachment` during file transfer.
- `download_attachment` returns `JIRA_ERROR` if its initial metadata fetch
  times out. A timeout during the file transfer returns `DOWNLOAD_FAILED`.
- Timeout messages come from the underlying httpx exception. They use the
  same error codes as other connection failures.

## Validation Notes

- JQL must include at least one bounding filter; semicolons and newlines are
  rejected.
- Bounding keywords: `project`, `assignee`, `reporter`, `created`, `updated`,
  `resolved`, `status`, `type`, `issuetype`, `priority`, `key`, `id`. They are
  matched as whole words outside quoted strings and outside the `ORDER BY`
  clause, so `text ~ "project plan" ORDER BY created` is still unbounded.
- Any one of those keywords satisfies the check. For example,
  `status = "Done"` searches every project the account can see.
- `limit` must be 1-100 (enforced by the input schema).
- `issue_key` pattern: `^[A-Z][A-Z0-9]+-[0-9]+$`;
  `project_key`: `^[A-Z][A-Z0-9]+$`. Both are trimmed and upper-cased first.
- `attachment_id` must be numeric.
- `list_sprints` needs `project_key` or `board_id`. `sprint_id` and `board_id`
  must be positive integers (booleans are rejected). `state` accepts only
  `active`, `future`, and `closed`, case-insensitive.
- `list_boards` accepts optional `project_key` and `board_type` (`scrum`,
  `kanban`, `simple`).
- `create_sprint`, `update_sprint`, and `start_sprint` validate `start_date`
  and `end_date` as ISO 8601 datetimes with a timezone offset (date-only and
  naive timestamps are rejected) and normalize them to millisecond precision.
  When both are supplied, `end_date` must be after `start_date`.
- `update_sprint` requires at least one of `name`, `start_date`, `end_date`, or
  `goal`, and rejects a blank `name`.
- `move_issues_to_sprint` and `move_issues_to_backlog` need at least one key in
  `issue_keys`. Every key must match the `issue_key` pattern, or the call
  returns `VALIDATION_ERROR`.
- `search_assignable_users` needs `project_key` or `issue_key` (`issue_key`
  wins), accepts `limit` 1-100, and rejects a blank `query`.
- `assign_issue` rejects a blank `assignee_account_id`; omit it or pass `null`
  to unassign.
- `transition` and comment `body` must not be empty or whitespace-only.
  Optional transition `comment` and `resolution` must also be non-empty when
  supplied.
- `update_issue` rejects an empty or whitespace-only `summary`, `priority`, or
  `assignee_account_id`. To unassign, pass `fields: {"assignee": null}`.
- `create_issue` rejects an empty or whitespace-only `priority` or
  `assignee_account_id`. Both tools trim these values before sending them.
- `search_issues` rejects an empty `fields` list; omit `fields` for the
  default set.
- `output_dir` must exist and be a directory when provided; when omitted the
  current working directory is used. An empty or whitespace-only
  `output_dir` returns `VALIDATION_ERROR`.
- An empty `config_id` returns `CONFIG_NOT_FOUND`; omit it to use the
  default instance.
- Filenames are sanitized before writing. Directory components (`/` or `\`)
  are dropped. The characters `: < > " | ? *` and NUL become `_`.
  Empty or dot-only names fall back to `attachment`.

## Common JQL Patterns

Quote JQL values that are reserved words. Unquoted reserved values cause
`INVALID_JQL` with a character offset. Reserved words include `ON`, `IN`,
`IS`, `TO`, `BY`, `AND`, `OR`, `NOT`, `NULL`, `EMPTY`, `WAS`, `CF`, and `FROM`.
Always quote project keys to avoid these conflicts: `project = "ON"`.

- Updated in range: `updated >= "2025-01-15" AND updated < "2025-01-16"`
- Created in range: `created >= "2025-01-01" AND created < "2025-02-01"`
- Current user involvement: `assignee = currentUser() OR reporter = currentUser()`
- Project filter: `project = "ONE"`
- Keyword search: `project = "ONE" AND text ~ "questionnaire"`
- Completed in window:
  `project = "ONE" AND status = "Done" AND resolved >= "2025-10-15"
  AND resolved < "2025-10-31"`
