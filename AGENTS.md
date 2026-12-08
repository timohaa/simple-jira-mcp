# AGENTS.md

Jira Cloud MCP server over stdio. **Never write to stdout** (no `print()`):
it carries the protocol. Log to stderr with `logging`.

Read the topic file in `docs/agents/` before working in its area:
[project](docs/agents/project.md) (commands, limits, releases),
[jira-api](docs/agents/jira-api.md), [testing](docs/agents/testing.md),
[writing-style](docs/agents/writing-style.md).

## Tests

- Name each test module for the behaviour it pins.
- Never skip silently. A missing dependency or fixture is a failure.
- Don't hand-write fake responses. Record the real response as a fixture
  and test against it.

## Before finishing

- Run `./check.sh` and report the actual results, including failures.

## This file

- Keep it under 2 KB. Put detail in topic files and link to them here.
