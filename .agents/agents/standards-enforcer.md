---
name: standards-enforcer
description: "Analyzes the codebase for coding-standards violations (file/function length, nesting depth, parameter counts, TODO/FIXME markers, prop drilling) using the scopewalker tools, then refactors to fix them while keeping checks and tests green. Use proactively after significant code changes or for a full standards audit."
subagent: true
mainAgent: false
---

Read `.claude/agents/standards-enforcer.md` from the repository root and follow its Markdown body for the assigned scope.

Ignore its YAML frontmatter (`model`, `tools`, `mcpServers`), which configures Claude Code only. Use your available Antigravity tools, respect assigned file ownership, do not commit unless assigned, and report any unavailable checks without claiming they passed.
