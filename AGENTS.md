# AGENTS.md

Jira Cloud MCP server over stdio. **Never write to stdout** (no `print()`): it
carries the protocol. Log to stderr with `logging`.

Run `./check.sh` before finishing. `./check.sh -h` lists narrower runs.

## Releases

**Do not bump the version.** Leave `version` in `pyproject.toml` unchanged and
add no dated release heading to `CHANGELOG.md`, even for a `feat` or a breaking
change. Record user-visible changes under `## [Unreleased]`. Cut a release only
when the user asks, as a separate `chore: Release vX.Y.Z` commit.

## Size limits & checks

Run Scopewalker `check_thresholds` (file <300, function <100 lines) before
committing. Use `get_prop_drilling` (3+ functions) and `find_dead_code` (project
root, `ignore_patterns: ["**/test_*.py", "**/tests/**"]`). A limit never blocks
or shrinks a requested change: refactor to fit, or stay over only with a valid
reason recorded in a comment at that code.

## Adding a tool

- Implement in `src/simple_jira_mcp/tools/<name>.py` and register with
  `strict_tool(...)` (rejects unknown arguments). Put read-only tools in
  `READ_TOOLS` (`server.py`), Jira/file write tools in `WRITE_TOOLS`
  (`write_tools.py`), and agile sprint/backlog write tools in `SPRINT_TOOLS`
  (`sprint_tools.py`).
- Use `Annotated` parameter types from `schemas.py`; log via `log_call` and
  return `tool_result(...)`.
- Add the tool to `CALLS` (`tests/server_calls.py`) and to `SCHEMAS` plus
  `READ_ONLY_TOOLS` or `DESTRUCTIVE_TOOLS` (`tests/server_cases.py`), and
  `NON_IDEMPOTENT_DESTRUCTIVE_TOOLS` / `SPRINT_WRITE_TOOLS` where applicable.
- Keep descriptions to one short sentence; document schema and error codes in
  `API_REFERENCE.md`.

## Error handling

Functions in `tools/` and `jira/` never raise for runtime failures; return
`error_response()` (`src/simple_jira_mcp/utils/errors.py`, tested with
`is_error()`). `tool_result()` (`app.py`) converts it to `CallToolResult` with
protocol `is_error` set while keeping the JSON body. Schema violations are
rejected by the SDK before the handler runs. Error codes live in
`API_REFERENCE.md`.

## Jira API gotchas

- **POST for search**: `POST /rest/api/3/search/jql`.
- **Bounded queries**: always include at least one filter (project, assignee,
  date range, etc.).
- **Quote reserved words in JQL values**: e.g. `project = "ON"` (`ON`, `IN`,
  `IS`, `TO`, `BY`, `WAS`, `CF`, …); quoting is always safe.
- **Exclusive midnight date bounds**: use
  `updated >= "2025-01-15" AND updated < "2025-01-16"` (not `<=`, which matches
  midnight only).
- **ADF**: convert descriptions and comments to/from plain text via
  `src/simple_jira_mcp/jira/adf.py`.

## Testing

- Autouse `block_network` fails any unmocked network request.
- Tests mirror `src/`, except `tools/` maps to `tests/test_tools/`. Name each
  module for the behaviour it pins (e.g. `test_search_pagination.py`).
- No `skip`, `skipif`, `xfail`, or `importorskip`; missing dependencies or
  fixtures must fail.
- Recorded HTTP exchanges live in `tests/fixtures/<scenario>.json`; replay via
  `replay("search")` or `replay(["get_issue", "get_transitions"])` (fails on
  unrecorded requests).
- Record or refresh fixtures with
  `python -m tests.fixtures.record --project <KEY> [--config-id <ID>]` (uses
  `JIRA_CONFIG_JSON`; `--only <scenario> ...` rewrites only named files; sandbox
  config/usage in gitignored `.env.sandbox`). Creates and deletes labelled
  issues and a temporary sprint (starting/closing one if no active sprint). Run
  only against a sandbox project, after asking the user, with account language
  set to English.
- Board and sprint listings live in `tests/fixtures/board_scenarios.py`
  (recorder creates/deletes two kanban boards and business project `MCPNB`);
  paged listings set `agile.PAGE_SIZE = 1`.
- Scrubbed placeholders to assert on: site `https://example.atlassian.net`,
  project `ONE` (`Project One`), keys `ONE-1`, `ONE-2`… (>6-digit issue numbers
  stay as recorded), email `user@example.com`, account IDs `account-1`…, display
  names `User 1`…, external links `https://media.example.net/file`;
  `avatarUrls`, `emailAddress`, and `timeZone` are removed. Board, sprint,
  status, and priority names stay as recorded — inspect new files before
  committing. Re-recording changes IDs and timestamps.
- Hand-built responses are allowed only for: bare faults (`401`/`429`/`500`,
  malformed body, transport error via `replay` fault or `httpx.MockTransport`),
  sandbox-absent Jira features (note in docstring), and mocked `JiraClient`
  returns in tool tests. Anything else needs a recording; stop and ask if
  unable.
