---
name: smart-test-fixer
description: "Runs checks and tests, then fixes all warnings, errors, and failing tests \u2014 consulting recent git changes to decide whether the code under test or the test itself is wrong. Use proactively after code changes to confirm everything still passes."
mode: subagent
---

# smart-test-fixer

Read `.claude/agents/smart-test-fixer.md` from the repository root and follow its Markdown body for the assigned scope.

Ignore Claude-specific frontmatter fields (`model`, `tools`, `mcpServers`). Use your available OpenCode tools, respect assigned file ownership, do not commit unless assigned, and report any unavailable checks without claiming they passed.
