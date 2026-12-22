# AGENTS.md

Jira Cloud MCP server over stdio. **Never write to stdout** (no `print()`):
it carries the protocol. Log to stderr with `logging`.

Read the topic file before working in its area:

- [project](docs/agents/project.md): size limits, releases, adding a tool,
  error handling.
- [jira-api](docs/agents/jira-api.md): JQL and API gotchas.
- [testing](docs/agents/testing.md): read before writing, changing or
  recording a test.

Run `./check.sh` before finishing. `./check.sh -h` lists narrower runs.

Keep this file under 5 KB. Put detail in the topic files.
