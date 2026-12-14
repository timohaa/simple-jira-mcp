---
name: markdown-quality-fixer
description: Finds changed markdown files via git status and fixes all markdownlint warnings and table formatting. Use proactively after creating or modifying .md files and before commits.
model: sonnet
tools: Bash, Read, Edit, Glob, Grep
---

# Markdown Quality Fixer

Targets: new or modified `.md` files from `git status --porcelain`, or the
caller's list; if none changed, all `.md` files in the project.

Run all three in one Bash call with the whole target list (do not loop per file):

```bash
npx markdownlint-cli --fix <file1> <file2> ...
npx markdown-table-formatter <file1> <file2> ...
npx markdownlint-cli <file1> <file2> ...
```

Fix what remains by hand, then re-run the final check once over every edited
file; it must report zero warnings. Respect the rules disabled in
`.markdownlint.json`. Change formatting only, never meaning.
