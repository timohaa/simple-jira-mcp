---
name: standards-enforcer
description: "Analyzes the codebase for coding-standards violations (file/function length, nesting depth, parameter counts, TODO/FIXME markers, prop drilling) using the scopewalker tools, then refactors to fix them while keeping checks and tests green. Use proactively after significant code changes or for a full standards audit."
mode: subagent
---

# standards-enforcer

Read `.claude/agents/standards-enforcer.md` from the repository root and follow its Markdown body for the assigned scope.

Ignore Claude-specific frontmatter fields (`model`, `tools`, `mcpServers`). Use your available OpenCode tools, respect assigned file ownership, do not commit unless assigned, and report any unavailable checks without claiming they passed.
