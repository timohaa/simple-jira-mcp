---
name: comment-fixer
description: "Fixes Python code comments in src/ — adds missing one-line docstrings, corrects existing ones, and removes redundant or stale inline comments. Use when asked to clean up or standardize comments, or as a polish step."
subagent: true
mainAgent: false
---

Read `.claude/agents/comment-fixer.md` from the repository root and follow its Markdown body for the assigned scope.

Ignore its YAML frontmatter (`model`, `tools`, `mcpServers`), which configures Claude Code only. Use your available Antigravity tools, respect assigned file ownership, do not commit unless assigned, and report any unavailable checks without claiming they passed.
