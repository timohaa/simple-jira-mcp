---
name: docs-reality-sync
description: "Audits documentation against the code and fixes discrepancies in paths, tool names, parameters, check.sh flags, error codes, and examples. Defaults to claims touched by recent changes; ask for a full audit explicitly. Use after refactoring, adding or removing tools, or renames."
mode: subagent
---

# docs-reality-sync

Read `.claude/agents/docs-reality-sync.md` from the repository root and follow its Markdown body for the assigned scope.

Ignore Claude-specific frontmatter fields (`model`, `tools`, `mcpServers`). Use your available OpenCode tools, respect assigned file ownership, do not commit unless assigned, and report any unavailable checks without claiming they passed.
