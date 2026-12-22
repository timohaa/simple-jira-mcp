---
name: lint-type-format-fixer
description: "Runs ruff lint, format, and mypy checks, then fixes all warnings and errors until every check passes. Use proactively after writing or modifying code and before commits."
subagent: true
mainAgent: false
---

Read `.claude/agents/lint-type-format-fixer.md` from the repository root and follow its Markdown body for the assigned scope.

Ignore its YAML frontmatter (`model`, `tools`, `mcpServers`), which configures Claude Code only. Use your available Antigravity tools, respect assigned file ownership, do not commit unless assigned, and report any unavailable checks without claiming they passed.
