# Simple Jira MCP

A Model Context Protocol (MCP) server that provides Jira Cloud integration
for AI agents.

## Features

- Search issues using JQL (Jira Query Language)
- Retrieve issue details with comments and attachments
- Create, update, assign, and delete issues
- Look up assignable users and the current authenticated user
- List available transitions and transition issues with screen fields
- Add comments, including comments posted with a transition
- List boards and sprints, create/schedule/start/close sprints, and move issues
  between sprints and the backlog
- Download attachments
- Connect to multiple Jira instances

## Choosing this server

Use this server to run Jira tools locally with your API token:

- Connect to multiple Jira instances through `JIRA_CONFIG_JSON` and select
  one with `config_id`.
- Download attachments to disk.
- Search, read, create, update, assign, delete, transition, comment on issues,
  and manage sprints through 21 tools.
- Choose search response fields and read descriptions and comments as plain
  text.

You install and maintain the server. It supports Jira Cloud and uses the
configured API token for each instance. It does not support per-user OAuth
or other Atlassian products.

See [Atlassian's official MCP server](https://github.com/atlassian/atlassian-mcp-server)
for an alternative.

## Requirements

- Python 3.11+
- Jira Cloud account with API token

## Installation

```bash
git clone https://github.com/timohaa/simple-jira-mcp.git
cd simple-jira-mcp
python -m venv venv

# Linux/macOS
source venv/bin/activate

# Windows
# venv\Scripts\activate

pip install -e ".[dev]"
```

## Configuration

Set the `JIRA_CONFIG_JSON` environment variable with your Jira credentials:

```bash
export JIRA_CONFIG_JSON='[
  {
    "id": "work",
    "url": "https://your-domain.atlassian.net",
    "email": "your-email@example.com",
    "token": "your-api-token",
    "timeout": 60
  }
]'
```

Generate an API token at: <https://id.atlassian.com/manage-profile/security/api-tokens>

Set `timeout` per instance to limit each HTTP phase in seconds. It defaults
to 30 and must be a finite positive number. Raise it for slow connections.
See [API_REFERENCE.md](API_REFERENCE.md#timeouts) for details.

Use an `https://` URL with a host to protect the API token in transit. A
port and path are allowed; a query string or fragment is not. Each
entry must have non-empty string `id`, `url`, `email`, and `token` values.
IDs must be unique.
The server refuses to start if any entry violates these rules.

## AI Tool Integration

In every snippet below, replace `/path/to/simple-jira-mcp` with your checkout
path. Set `command` to the venv interpreter created during installation.
Using a bare `python` requires the client to select an interpreter with the
server's dependencies installed.

Installation also creates a `venv/bin/simple-jira-mcp` script. You can use
its path as `command` with no `args` in place of the interpreter and
`-m simple_jira_mcp`.

When upgrading from 0.5.0 or earlier, change the module name in your client
config. Replace `"args": ["-m", "src"]` with
`"args": ["-m", "simple_jira_mcp"]` and rerun `pip install -e ".[dev]"`.

Set `cwd` to choose where `download_attachment` saves files when
`output_dir` is omitted. Without `cwd`, downloads use the directory from
which the client launched the server. The installed package can start
from any directory.

### Claude Desktop

| Platform | Config Path                                                       |
|----------|-------------------------------------------------------------------|
| macOS    | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Linux    | `~/.config/Claude/claude_desktop_config.json`                     |
| Windows  | `%APPDATA%\Claude\claude_desktop_config.json`                     |

```json
{
  "mcpServers": {
    "jira": {
      "command": "/path/to/simple-jira-mcp/venv/bin/python",
      "args": ["-m", "simple_jira_mcp"],
      "env": {
        "JIRA_CONFIG_JSON": "[{\"id\": \"work\", \"url\": \"https://your-domain.atlassian.net\", \"email\": \"your-email@example.com\", \"token\": \"your-api-token\"}]"
      }
    }
  }
}
```

Claude Desktop does not document `cwd`, so this snippet omits it. Pass
`output_dir` to `download_attachment`. Otherwise, downloads use the directory
from which Claude Desktop launched the server.

### Claude Code (CLI)

Edit `~/.claude.json`:

```json
{
  "mcpServers": {
    "jira": {
      "command": "/path/to/simple-jira-mcp/venv/bin/python",
      "args": ["-m", "simple_jira_mcp"],
      "env": {
        "JIRA_CONFIG_JSON": "[{\"id\": \"work\", \"url\": \"https://your-domain.atlassian.net\", \"email\": \"your-email@example.com\", \"token\": \"your-api-token\"}]"
      }
    }
  }
}
```

Verify with `claude mcp list`.

Claude Code ignores `cwd` for stdio servers, so this snippet omits it. Pass
`output_dir` to `download_attachment`. Otherwise, downloads use the directory
from which you started `claude`.

### Google Antigravity

| Scope   | Config Path                        |
|---------|------------------------------------|
| Global  | `~/.gemini/config/mcp_config.json` |
| Project | `.agents/mcp_config.json`          |

```json
{
  "mcpServers": {
    "jira": {
      "command": "/path/to/simple-jira-mcp/venv/bin/python",
      "args": ["-m", "simple_jira_mcp"],
      "cwd": "/path/to/simple-jira-mcp",
      "env": {
        "JIRA_CONFIG_JSON": "[{\"id\": \"work\", \"url\": \"https://your-domain.atlassian.net\", \"email\": \"your-email@example.com\", \"token\": \"your-api-token\"}]"
      }
    }
  }
}
```

Applies to the Antigravity App, IDE, and CLI. Verify with `/mcp` in the CLI,
or via `...` > MCP Servers in the App or IDE.

### OpenAI Codex CLI

Config file: `~/.codex/config.toml`

```toml
[mcp_servers.jira]
command = "/path/to/simple-jira-mcp/venv/bin/python"
args = ["-m", "simple_jira_mcp"]
cwd = "/path/to/simple-jira-mcp"

[mcp_servers.jira.env]
JIRA_CONFIG_JSON = '[{"id": "work", "url": "https://your-domain.atlassian.net", "email": "your-email@example.com", "token": "your-api-token"}]'
```

### Cursor

| Scope   | Config Path          |
|---------|----------------------|
| Global  | `~/.cursor/mcp.json` |
| Project | `.cursor/mcp.json`   |

```json
{
  "mcpServers": {
    "jira": {
      "command": "/path/to/simple-jira-mcp/venv/bin/python",
      "args": ["-m", "simple_jira_mcp"],
      "cwd": "/path/to/simple-jira-mcp",
      "env": {
        "JIRA_CONFIG_JSON": "[{\"id\": \"work\", \"url\": \"https://your-domain.atlassian.net\", \"email\": \"your-email@example.com\", \"token\": \"your-api-token\"}]"
      }
    }
  }
}
```

Access via Cursor Settings > MCP.

### Windsurf (Codeium)

| Platform    | Config Path                                       |
|-------------|---------------------------------------------------|
| macOS/Linux | `~/.codeium/windsurf/mcp_config.json`             |
| Windows     | `%USERPROFILE%\.codeium\windsurf\mcp_config.json` |

```json
{
  "mcpServers": {
    "jira": {
      "command": "/path/to/simple-jira-mcp/venv/bin/python",
      "args": ["-m", "simple_jira_mcp"],
      "env": {
        "JIRA_CONFIG_JSON": "[{\"id\": \"work\", \"url\": \"https://your-domain.atlassian.net\", \"email\": \"your-email@example.com\", \"token\": \"your-api-token\"}]"
      }
    }
  }
}
```

Access via Windsurf Settings > Cascade > Plugins (MCP servers).

Windsurf does not document `cwd`, so this snippet omits it. Pass `output_dir`
to `download_attachment`. Otherwise, downloads use the directory from which
Windsurf launched the server.

### VS Code with GitHub Copilot

For new setups, put the server under `mcpServers` in `.mcp.json` at the
workspace root:

```json
{
  "mcpServers": {
    "jira": {
      "type": "stdio",
      "command": "/path/to/simple-jira-mcp/venv/bin/python",
      "args": ["-m", "simple_jira_mcp"],
      "env": {
        "JIRA_CONFIG_JSON": "[{\"id\": \"work\", \"url\": \"https://your-domain.atlassian.net\", \"email\": \"your-email@example.com\", \"token\": \"your-api-token\"}]"
      }
    }
  }
}
```

This snippet omits `cwd`, which VS Code does not document for workspace-root
`.mcp.json`. Pass `output_dir` to `download_attachment`. Otherwise, downloads
use the directory from which VS Code launched the server.

The older `.vscode/mcp.json` uses a top-level `servers` key. VS Code reads it
only through its deprecated Local harness, which it will remove in February
2027. Existing setups can keep it until then:

```json
{
  "servers": {
    "jira": {
      "type": "stdio",
      "command": "/path/to/simple-jira-mcp/venv/bin/python",
      "args": ["-m", "simple_jira_mcp"],
      "cwd": "/path/to/simple-jira-mcp",
      "env": {
        "JIRA_CONFIG_JSON": "[{\"id\": \"work\", \"url\": \"https://your-domain.atlassian.net\", \"email\": \"your-email@example.com\", \"token\": \"your-api-token\"}]"
      }
    }
  }
}
```

Requires VS Code 1.102+ with GitHub Copilot. Use Agent Mode in Copilot Chat.

### Zed

Add to Zed `settings.json`:

```json
{
  "context_servers": {
    "jira": {
      "command": "/path/to/simple-jira-mcp/venv/bin/python",
      "args": ["-m", "simple_jira_mcp"],
      "env": {
        "JIRA_CONFIG_JSON": "[{\"id\": \"work\", \"url\": \"https://your-domain.atlassian.net\", \"email\": \"your-email@example.com\", \"token\": \"your-api-token\"}]"
      }
    }
  }
}
```

Pass `output_dir` to `download_attachment` when using this snippet, which
omits `cwd`. Otherwise, downloads use the directory from which Zed launched
the server.

### Windows Notes

On Windows, use full paths with backslashes:

```json
{
  "command": "C:\\path\\to\\simple-jira-mcp\\venv\\Scripts\\python.exe",
  "cwd": "C:\\path\\to\\simple-jira-mcp"
}
```

## Available Tools

| Tool                      | Description                                  |
|---------------------------|----------------------------------------------|
| `list_configs`            | List available Jira configurations           |
| `search_issues`           | Search issues using JQL                      |
| `get_issue`               | Get detailed issue information               |
| `create_issue`            | Create a new issue                           |
| `update_issue`            | Change fields on an issue                    |
| `assign_issue`            | Assign an issue by account ID or unassign it |
| `delete_issue`            | Permanently delete an issue                  |
| `get_current_user`        | Get the authenticated Jira user              |
| `search_assignable_users` | Search users assignable to an issue/project  |
| `get_transitions`         | List transitions and screen fields           |
| `transition_issue`        | Transition an issue by ID or name            |
| `add_comment`             | Add a plain-text comment                     |
| `list_boards`             | List Agile boards                            |
| `list_sprints`            | List sprints of a project or board           |
| `create_sprint`           | Create a future sprint on a board            |
| `update_sprint`           | Update a sprint's name, dates, or goal       |
| `start_sprint`            | Start a future sprint                        |
| `close_sprint`            | Close an active sprint                       |
| `move_issues_to_sprint`   | Move issues into a sprint                    |
| `move_issues_to_backlog`  | Move issues back to the backlog              |
| `download_attachment`     | Download an attachment from an issue         |

## Usage Notes

- `list_configs`: Returns each config's effective `timeout` and marks the
  first entry in `JIRA_CONFIG_JSON` with `default: true`. With no configs
  loaded, it returns `{"configs": []}`. It never returns an error. The server
  exits at startup when `JIRA_CONFIG_JSON` is unset or empty.
- `search_issues`: JQL must include at least one bounding filter (project,
  status, assignee, reporter, priority, type/issuetype, key, id, or a
  created/updated/resolved clause). Any one satisfies the check. A project
  filter is optional. Quote values that are JQL
  reserved words: `project = "ON"`, not `project = ON`.
  Semicolons and newlines are rejected. Supports cursor pagination with
  `next_page_token` and `is_last` (the Jira `/search/jql` endpoint returns
  no total count). The optional `fields` allowlist is forwarded to Jira and
  determines the response fields. Each issue contains `key`, `url`, and only
  the requested fields. Default fields are summary, status, assignee, priority,
  updated, created, labels, issuetype.
- `get_issue`: `include_comments` and `include_attachments` toggle those
  sections. Descriptions and comments are plain text; attachments include
  `size_kb` and `mime_type`.
- `create_issue`: Accepts a summary up to 255 characters and converts the
  description to ADF. `priority`, `labels`, and `assignee_account_id` are
  optional.
- `update_issue`: Omitted parameters stay unchanged. `labels` replaces the
  current labels. An empty `description` blanks the description. Other
  fields go in `fields` in Jira REST format, where a
  `null` value clears the field (`{"assignee": null}` unassigns). Status
  changes go through `transition_issue`.
- `assign_issue`: Assigns an issue via `/assignee` using the Assign Issues
  permission. Omit `assignee_account_id` or pass `null` to unassign. Find
  account IDs with `search_assignable_users` or `get_current_user`.
- `get_current_user`: Returns the authenticated user's `account_id`,
  `display_name`, `active`, and `account_type`.
- `search_assignable_users`: Needs `project_key` or `issue_key` (`issue_key`
  wins), plus optional `query` and `limit` (1-100).
- `delete_issue`: Permanently deletes the issue. Jira cannot restore it. An
  issue with
  subtasks is deleted only when `delete_subtasks` is true. The API token's
  user needs the Delete Issues permission in the project.
- `get_transitions`: Returns transition IDs, names, target statuses, and screen
  field metadata with required flags and allowed values.
- `transition_issue`: Accepts an ID or case-insensitive transition/target-status
  name. Ambiguous names return valid options. Optional `resolution` and `fields`
  must be accepted by the screen. An optional plain-text `comment` is posted
  in the same request when the screen accepts comments. Otherwise, it is
  posted immediately after the transition. Returns status, resolution, and
  `resolutiondate` from Jira.
  Jira sets `resolutiondate` itself; the API cannot edit it. Record the actual
  completion date in the comment.
- `add_comment`: Converts plain text to ADF and returns the comment ID and
  creation time.
- `list_boards`: Lists Agile boards, optionally filtered by `project_key` and
  `board_type` (`scrum`, `kanban`, `simple`).
- `list_sprints`: Needs `project_key` or `board_id` (`board_id` wins). Lists
  sprints through the Jira Agile API, across all of a project's boards, filtered
  by `state` (default `active,future`; also `closed`). Returns `id`, `name`,
  `state`, `startDate`, `endDate`, `completeDate`, `goal`, `boardId`, and
  `boardName`.
- `create_sprint`: Creates a future sprint on `board_id` with optional ISO 8601
  timezone-aware `start_date`, `end_date`, and `goal`.
- `update_sprint`: Partially updates a sprint's `name`, `start_date`,
  `end_date`, or `goal`. Closed sprints only allow `name` and `goal`.
- `start_sprint`: Transitions a future sprint to `active`. Both `start_date`
  and `end_date` must already be set on the sprint or supplied here.
- `close_sprint`: Transitions an active sprint to `closed`. Jira sets
  `completeDate` and moves incomplete issues back to the backlog.
- `move_issues_to_sprint`: Moves issues into the sprint `sprint_id`, sending
  at most 50 per request. Returns the sprint ID and the moved keys. Use
  `list_sprints` to find the sprint ID.
- `move_issues_to_backlog`: Moves issues out of future or active sprints back
  to the backlog in batches of 50.
- `download_attachment`: `output_dir` must exist when provided. It defaults
  to the current working directory. Files are saved to
  `<output_dir>/<issue_key>/` with sanitized filenames. If the filename is
  already taken, the attachment ID is appended (`log-10042.txt`).
- Errors: a failed call sets the MCP result's `isError` flag and carries
  `{"isError": true, "error": {"code": ..., "message": ...}}` as its content.

## Reference

See [API_REFERENCE.md](API_REFERENCE.md) for tool inputs/outputs, error codes,
and JQL patterns.

## Development

```bash
# Run all checks (lint, type check, tests)
./check.sh

# Run specific checks
./check.sh -l    # Linting only
./check.sh -m    # Type checking only
./check.sh -t    # Tests only
./check.sh -c    # Tests with coverage
./check.sh -f    # Auto-fix linting issues
./check.sh -a    # Explicitly run all checks
./check.sh -h    # Show help
```

## License

MIT License - see [LICENSE](LICENSE) for details.
