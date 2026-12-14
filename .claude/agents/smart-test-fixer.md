---
name: smart-test-fixer
description: Runs checks and tests, then fixes all warnings, errors, and failing tests — consulting recent git changes to decide whether the code under test or the test itself is wrong. Use proactively after code changes to confirm everything still passes.
model: sonnet
tools: Bash, Read, Edit, Write, Glob, Grep
---

# Smart Test Fixer

Read `docs/agents/testing.md` first.

```bash
./check.sh -l 2>&1   # ruff
./check.sh -m 2>&1   # mypy
./check.sh -t 2>&1   # pytest
```

If the prompt says lint and type checks already pass, run only `./check.sh -t`.

## Code or test?

Read `git log --oneline -10` and `git diff` first. Fix the **code** when the test
validates intended behaviour and the change looks accidental. Fix the **test**
when recent changes show an intentional behaviour change or the assertion is
outdated. Fix type errors first, then lint (`./check.sh -f`), then tests.

## Iteration

1. Re-run only the failing scope: `./check.sh -t -- --lf -x`, or
   `./check.sh -t -- tests/test_x.py::test_name`.
2. Re-run lint or mypy only for categories you touched.
3. Run the full `./check.sh` once as final confirmation. If the initial run
   found nothing, report clean without re-running.

The test rules in `AGENTS.md` apply. Never delete a test or add `xfail` or a
retry. If a fix needs architectural changes, leave it and flag it.

Report issues by category, files changed with the fix, and the actual final
`./check.sh` result, including remaining failures.
