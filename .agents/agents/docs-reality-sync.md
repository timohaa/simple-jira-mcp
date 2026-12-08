---
name: docs-reality-sync
description: "Audits documentation against the code and fixes discrepancies in paths, tool names, parameters, check.sh flags, error codes, and examples. Defaults to claims touched by recent changes; ask for a full audit explicitly. Use after refactoring, adding or removing tools, or renames."
subagent: true
mainAgent: false
---

Read `.claude/agents/docs-reality-sync.md` from the repository root and follow its Markdown body as your workflow for the assigned scope.

Ignore its YAML frontmatter (`model`, `tools`, `mcpServers`), which configures Claude Code only. Use your available Antigravity tools (mapping `Read`/`Edit`/`Write`/`Bash`/`Glob`/`Grep`/`WebSearch` to native file, shell, and search tools, using `rg` or shell searches as needed). Report any unavailable tools or checks you could not run without claiming they passed.
