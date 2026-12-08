---
name: comment-fixer
description: "Fixes Python code comments in src/ — adds missing one-line docstrings, corrects existing ones, and removes redundant or stale inline comments. Use when asked to clean up or standardize comments, or as a polish step."
subagent: true
mainAgent: false
---

Read `.claude/agents/comment-fixer.md` from the repository root and follow its Markdown body as your workflow for the assigned scope.

Ignore its YAML frontmatter (`model`, `tools`, `mcpServers`), which configures Claude Code only. Use your available Antigravity tools (mapping `Read`/`Edit`/`Write`/`Bash`/`Glob`/`Grep`/`WebSearch` to native file, shell, and search tools, using `rg` or shell searches as needed). Report any unavailable tools or checks you could not run without claiming they passed.
