# Efficiency Rules

- **Narrow reads**: Never `cat` files >120 lines. First `grep -n` for target symbols/functions (cap with `head -n 40`), then `sed -n` only the relevant function or block (~50–100 lines, not the whole file/class).
- **Minimal code fix only**: Edit only source files needed for the bug. Never read or edit changelogs, release notes, or unrelated docs unless explicitly requested.
- **Lean verification**: Run targeted existing tests with quiet flags (`-q --tb=short --no-header -W ignore` or `-v 0`) plus a brief inline `python -c` check covering the issue and edge cases. Do not append new test methods to repository test files unless explicitly requested or an existing test must be updated for the fix. Do not run linters.
- **Few turns, terse output**: Batch related commands in one `Bash` call (`;` or `&&`), and combine your edit with verification once the root cause is clear. Skip redundant `git diff` dumps once verified. No narration between tool calls.
- **Final reply**: Literally 1 short line (e.g. `Done.`), no summary.
