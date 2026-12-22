---
name: comment-fixer
description: "Fixes Python code comments in src/ — adds missing one-line docstrings, corrects existing ones, and removes redundant or stale inline comments. Use when asked to clean up or standardize comments, or as a polish step."
---

Read `.claude/agents/comment-fixer.md` from the repository root and follow its Markdown body for the assigned scope.

Ignore Claude-specific frontmatter fields (`tools`, `mcpServers`). Use your available Cursor tools, respect assigned file ownership, do not commit unless assigned, and report any unavailable checks without claiming they passed.
