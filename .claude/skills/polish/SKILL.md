---
name: polish
description: Run the full quality pipeline — lint/type/test fix, test quality and pruning, standards enforcement, comment cleanup + docs sync, conditional AGENTS.md enforcement, and final verification.
disable-model-invocation: true
---

# Polish

Run these steps with the **Agent tool** (`subagent_type` as named), in order.
Announce each step, wait for it, and summarize what it fixed, passed or skipped.

| Step | Who                                   | Purpose                                                                                                                                                                           |
|------|---------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 1    | `smart-test-fixer`                    | Run lint, mypy, and tests and fix everything, so later agents work on clean code.                                                                                                 |
| 1b   | `test-quality-enforcer`               | Audit and prune the whole test suite on step 1's green run; it checks each prune with `./check.sh -c`.                                                                            |
| 2    | `standards-enforcer`                  | Fix standards violations; it self-verifies with scoped tests plus one full `./check.sh` if it edits.                                                                              |
| 3    | `comment-fixer` ∥ `docs-reality-sync` | Launch both in one message; they edit disjoint files (`src/**/*.py` vs `*.md`). Tell docs-reality-sync to use its default changed-scope mode.                                     |
| 4    | `agents-md-enforcer` (conditional)    | Run only if `AGENTS.md`, `GEMINI.md` or a `docs/agents/` topic file appears in `git status`/`git diff` or was edited in step 3. Otherwise record "skipped — AGENTS.md unchanged". |
| 5    | you, inline                           | Final verification, below.                                                                                                                                                        |

Put this line in every agent's prompt: "If you make no file changes, do not
re-run checks to confirm — report clean based on your initial run."

## Step 5: inline verification

1. **Code**: only if steps 1b–3 changed a `.py` file, run `./check.sh` once. If
   it fails, spawn `smart-test-fixer`.
2. **Markdown**: in one Bash call over every changed `.md` file:

   ```bash
   npx markdownlint-cli --fix <file1> <file2> ...
   npx markdown-table-formatter <file1> <file2> ...
   npx markdownlint-cli <file1> <file2> ...
   ```

   Fix simple leftovers with Edit and re-run the final check once. Spawn
   `markdown-quality-fixer` only if many judgment-heavy warnings remain.

## Rules

- Never skip steps 1–3 (including 1b), even if the code looks clean. Steps
  4–5 skip only on their stated conditions; record the skip.
- If a step fails in a way that cannot be auto-fixed, note it and continue.
- The full suite should run about twice in a clean pipeline (step 1, and
  step 5 when needed), plus step 1b's coverage runs when it prunes. Agents
  iterate with targeted runs (`./check.sh -t -- --lf -x`).

End with a "Polish Complete" table: one row per step (1, 1b, 2, 3a, 3b, 4, 5) with
its result or skip reason.
