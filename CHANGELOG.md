# Changelog

<!-- markdownlint-disable MD024 -->
<!-- Keep the full history together so links to older releases stay valid. -->

This file records notable changes to the project.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.12.1] - 2026-12-29

### Changed

- The server now requires MCP Python SDK 2.4.1 or later in the 2.x series.
  The minimum Pydantic version is 2.12, matching the SDK.

### Security

- The server requires AnyIO 4.14.2 or later for fixes to TLS hostname
  handling and process pool workers.
- Builds require setuptools 84.1.0 or later for a Windows path handling fix.
- Tests require pytest 9.0.3 or later in the 9.x series for a fix to
  temporary directory handling.

## [0.12.0] - 2026-12-22

### Changed

- Every tool schema sets `additionalProperties: false`, and a call with an
  unknown argument fails with `isError` instead of silently using defaults
- `transition_issue` is annotated as destructive and non-idempotent, and
  `move_issues_to_sprint` and `move_issues_to_backlog` as destructive and
  idempotent, so clients can ask before running them

### Fixed

- Jira error messages that append `Other errors: ...` no longer end in a double
  period

## [0.11.1] - 2026-12-14

### Fixed

- `adf_to_text` preserves mentions, dates, Smart Links, emoji, statuses, and
  inline formatting inside Jira `taskItem`, `decisionItem`, and media `caption`
  blocks
- `download_attachment` rejects a symlinked `<issue_key>` directory and writes
  ID-suffixed overwrites via a temporary file so failed or concurrent
  re-downloads preserve existing files
- Config URL validation rejects control characters, whitespace, port `0`, and
  embedded credentials at startup instead of failing on requests or exposing
  credentials in `list_configs`
- Sprint date validation rejects sub-minute UTC offsets and compares timestamps
  after millisecond truncation
- Agile pagination stops on null or non-boolean `isLast`, `search_issues`
  treats an empty or non-string `nextPageToken` as absent, and Jira error
  responses keep multiple `errorMessages` and sibling field errors

## [0.11.0] - 2026-12-11

### Added

- `get_current_user` returns the authenticated Jira user's account ID and
  display name
- `search_assignable_users` searches users who can be assigned to an issue or
  project
- `assign_issue` assigns or unassigns an issue through
  `/rest/api/3/issue/{key}/assignee`
- `list_boards` lists Agile boards with optional project and type filters
- `create_sprint`, `update_sprint`, `start_sprint`, and `close_sprint` manage
  the Agile sprint lifecycle
- `move_issues_to_backlog` moves issues out of sprints back to the backlog in
  batches of 50

### Changed

- `list_sprints` now includes `completeDate` and `goal` for each sprint

## [0.10.0] - 2026-12-02

### Changed

- `search_issues` returns `VALIDATION_ERROR` for an empty `fields` list
- An empty `config_id` returns `CONFIG_NOT_FOUND` instead of selecting the
  default instance
- `download_attachment` returns `VALIDATION_ERROR` for an empty `output_dir`
- `create_issue` returns `VALIDATION_ERROR` for a blank `priority` or
  `assignee_account_id`, and trims `issue_type`, `priority` and
  `assignee_account_id`. `update_issue` trims the same two parameters
- `list_sprints` and `move_issues_to_sprint` reject boolean IDs
- Startup rejects configs with non-string required fields, a URL without a
  host, or a non-finite `timeout`
- Startup rejects a config URL with a malformed port, a query string or a
  fragment
- Issue keys, project keys and attachment IDs accept ASCII digits only and
  reject a trailing newline
- `search_issues` rejects a boolean `limit`

### Fixed

- `download_attachment` no longer writes through a symlink. A symlink at the
  target path counts as taken, and one at the ID-suffixed path returns
  `DOWNLOAD_FAILED`
- Parallel downloads of same-named attachments no longer write to the same
  file
- `search_issues` derives `is_last` from the next page token when Jira omits
  `isLast` or sends a non-boolean value
- `search_issues` ignores bounding keywords on later lines of a multi-line
  `ORDER BY` clause when checking that a query is bounded
- An attachment whose `filename` is not a string in Jira's response reports
  `filename` as null
- `download_attachment` no longer deletes an existing file when it cannot
  open the target, and removes the partial file when the download is
  cancelled
- Descriptions and comments keep Smart Links, mentions, statuses, emoji and
  dates instead of dropping them
- Text with Windows line endings or three or more consecutive newlines
  converts to clean paragraphs
- `search_issues` handles escaped quotes in JQL strings when checking that a
  query is bounded
- `update_issue` returns `INVALID_PRIORITY` only when Jira rejects the
  `priority` field with a 400
- `null` or unexpected types in Jira responses no longer raise exceptions

## [0.9.0] - 2026-11-11

### Added

- `list_sprints` lists sprints of a board or of all boards in a project
  through the Jira Agile API
- `move_issues_to_sprint` moves issues into a sprint in batches of 50
- `BOARD_NOT_FOUND` and `SPRINT_NOT_FOUND` error codes

## [0.8.1] - 2026-10-11

### Changed

- `create_issue` names the rejected priority in `INVALID_PRIORITY` and lists
  the ones the issue type accepts, matching `update_issue`

## [0.8.0] - 2026-10-11

### Added

- `get_issue` returns `duedate`

### Changed

- Revise documentation, tool descriptions, docstrings, and comments for
  concise, direct language
- `update_issue` returns `INVALID_PRIORITY` instead of `VALIDATION_ERROR` when
  Jira rejects the `priority` parameter. The message names the priority and
  lists the ones the issue accepts

### Fixed

- `transition_issue` no longer loses the comment on transitions without a
  comment field. Jira ignores a comment sent with such a transition, so it is
  now posted in a separate request after the transition. If that request
  fails, the error message says the transition succeeded

## [0.7.0] - 2026-10-11

### Added

- `update_issue` tool changes summary, description, priority, labels, and
  assignee, plus any other field through `fields` in Jira REST format. A
  `null` value in `fields` clears a field
- `delete_issue` tool permanently deletes an issue, and its subtasks when
  `delete_subtasks` is true
- Both tools are annotated as destructive and idempotent, so clients can ask
  for confirmation before running them

### Changed

- Tool registration is split across `app.py` (server instance and shared
  helpers), `server.py` (read-only tools and the entry point), and
  `write_tools.py` (tools that change Jira or local files). The launch
  command is unchanged

## [0.6.0] - 2026-10-10

### Breaking

- The Python package is now `simple_jira_mcp` (was `src`). Change
  `"args": ["-m", "src"]` to `"args": ["-m", "simple_jira_mcp"]` in MCP client
  configs and reinstall with `pip install -e ".[dev]"`
- Failed tool calls now set the MCP result's `isError` flag. The
  `{"isError": true, "error": {...}}` body is unchanged. Clients can continue
  reading the error code and now also see the protocol error flag
- Arguments that violate a tool's input schema (`limit` outside 1-100, an
  unknown `fields` value, a wrong type) are rejected by the SDK with a
  plain-text message before the tool runs, in place of `VALIDATION_ERROR`
- `JIRA_CONFIG_JSON` entries must use an `https://` URL, must not have empty
  `id`, `url`, `email`, or `token` values, and must have unique `id` values.
  The server exits at startup otherwise
- Requires MCP Python SDK 2.x (`mcp>=2.3,<3`)

### Added

- `simple-jira-mcp` console script
- Parameter descriptions, a `limit` range, and a `fields` enum in the tool
  input schemas
- Tool titles and annotations: the four read tools are marked read-only
- Server `instructions` describing `config_id` and the transition workflow
- GitHub Actions workflow running `./check.sh` on Python 3.11 and 3.14

### Changed

- One pooled HTTP client per Jira config replaces a new connection per
  request; pooled clients are closed on shutdown
- `download_attachment` streams to disk in chunks and removes the partial
  file when a download fails partway
- `download_attachment` appends the attachment ID to the filename when the
  target path already exists, so same-named attachments no longer overwrite
  each other
- JQL text is logged at DEBUG; INFO logs record only that a search ran
- Runtime and dev dependencies have version bounds; `requirements.txt` and
  `requirements-dev.txt` are removed in favor of `pyproject.toml`

### Fixed

- Fresh installs failed with `ModuleNotFoundError: mcp.server.fastmcp`
  because the unbounded `mcp` dependency resolved to 2.x
- A success response whose body is not a JSON object now returns
  `JIRA_ERROR` from `search_issues`, `get_issue`, and `create_issue`
- `JiraConfig` no longer includes the API token in its `repr`

## [0.5.0] - 2026-10-01

### Added

- `get_transitions` tool lists the workflow transitions available for an
  issue, including the fields each transition screen accepts
- `transition_issue` tool moves an issue through its workflow. The
  transition can be given by ID, name, or target status, and may carry an
  optional comment, resolution, and transition-screen fields. Unknown or
  ambiguous names return `VALIDATION_ERROR` with the valid options
- `add_comment` tool adds a plain-text comment to an issue, converted to ADF

### Documentation

- Document the three workflow tools in `README.md` and `API_REFERENCE.md`

## [0.4.0] - 2026-08-01

### Changed

- Clarify which clauses satisfy the `search_issues` bounding check. The
  previous "Requires bounded query" wording suggested a project filter was
  required
- `UNBOUNDED_QUERY` errors now list the accepted bounding keywords

### Added

- Optional per-config `timeout` field in `JIRA_CONFIG_JSON` (seconds,
  defaults to 30.0) controlling the HTTP timeout for that instance; a
  non-numeric or non-positive value is rejected at startup
- `list_configs` now reports each config's effective `timeout`

### Documentation

- Document HTTP timeout limits for requests and attachment downloads,
  including the error codes returned on timeout
- Document that `list_configs` never returns an error and reports
  `{"configs": []}` when no configurations are loaded
- Document that `download_attachment` buffers the whole attachment in memory
- Document that JQL values which are reserved words must be quoted
  (`project = "ON"`)

## [0.3.0] - 2026-07-26

### Changed

- Return `key`, `url`, and the requested `fields` in `search_issues` responses.
  Previously, each issue had a fixed set of keys
- ADF-to-text conversion joins adjacent inline nodes without inserting spaces
  (formatting marks no longer split words) and separates block nodes with
  blank lines instead of single spaces
- `key` is no longer selectable in `search_issues` `fields` — it is always
  returned, and requesting it now returns `VALIDATION_ERROR`
- The package installs as `src` rather than exposing `jira`, `tools`, and
  `utils` as top-level modules, so `python -m src` works outside the
  project directory

### Fixed

- JQL bound checks match bounding keywords as whole words and ignore matches
  inside quoted strings and the `ORDER BY` clause
- Attachment filename sanitization strips Windows-style path separators and
  rejects dot-only names (`.`, `..`), falling back to `attachment`
- Attachment downloads report file-write failures as `DOWNLOAD_FAILED`
  instead of raising
- `search_issues` derives `is_last` from `next_page_token` when Jira omits
  `isLast`, so clients no longer stop paginating while a page remains

## [0.2.0] - 2026-07-03

### Changed

- Reduced MCP tool schema token usage by ~50%
- Refactored issue creation to use a params object and improved ADF text
  conversion

### Removed

- Deprecated `start_at` parameter from `search_issues` (use token-based
  pagination instead)

## [0.1.0] - 2025-12-12

### Added

- Initial release
- `list_configs` tool for listing available Jira configurations
- `search_issues` tool for JQL-based issue search
- `get_issue` tool for retrieving issue details with comments and attachments
- `create_issue` tool for creating new issues
- `download_attachment` tool for downloading attachments
- Multi-configuration support via `JIRA_CONFIG_JSON` environment variable
- Input validation for issue keys, project keys, and JQL queries
- ADF (Atlassian Document Format) conversion utilities
- Structured error responses with error codes
