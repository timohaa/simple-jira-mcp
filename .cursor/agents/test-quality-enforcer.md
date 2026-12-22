---
name: test-quality-enforcer
description: "Audits the pytest suite against the Testing section of AGENTS.md, fixes violations, and prunes or merges tests whose coverage another test fully subsumes. Runs after smart-test-fixer on a green suite."
---

Read `.claude/agents/test-quality-enforcer.md` from the repository root and follow its Markdown body for the assigned scope.

Ignore Claude-specific frontmatter fields (`tools`, `mcpServers`). Use your available Cursor tools, respect assigned file ownership, do not commit unless assigned, and report any unavailable checks without claiming they passed.
