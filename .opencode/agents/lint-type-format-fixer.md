---
name: lint-type-format-fixer
description: "Runs ruff lint, format, and mypy checks, then fixes all warnings and errors until every check passes. Use proactively after writing or modifying code and before commits."
mode: subagent
---

# lint-type-format-fixer

Read `.claude/agents/lint-type-format-fixer.md` from the repository root and follow its Markdown body for the assigned scope.

Ignore Claude-specific frontmatter fields (`model`, `tools`, `mcpServers`). Use your available OpenCode tools, respect assigned file ownership, do not commit unless assigned, and report any unavailable checks without claiming they passed.
