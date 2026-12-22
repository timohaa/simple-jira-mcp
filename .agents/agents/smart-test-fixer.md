---
name: smart-test-fixer
description: "Runs checks and tests, then fixes all warnings, errors, and failing tests — consulting recent git changes to decide whether the code under test or the test itself is wrong. Use proactively after code changes to confirm everything still passes."
subagent: true
mainAgent: false
---

Read `.claude/agents/smart-test-fixer.md` from the repository root and follow its Markdown body for the assigned scope.

Ignore its YAML frontmatter (`model`, `tools`, `mcpServers`), which configures Claude Code only. Use your available Antigravity tools, respect assigned file ownership, do not commit unless assigned, and report any unavailable checks without claiming they passed.
