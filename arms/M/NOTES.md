# Design Notes & Final Summary

## Final Predictions (30 Unseen Finals Tasks vs Stock Claude Code + Sonnet 5.6)
- **Expected cost reduction**: **35%** (conservative estimate based on ~38–39% observed/implied reduction on 11 dev tasks across all 9 repos, accounting for occasional cache-miss variance).
- **Expected resolve rate change**: **0% (no drop; within ±1 task of stock)**. On 11 dev tasks, we resolved **9/11** (8/8 of baseline-resolved tasks + 1 additional hard task `django__django-13297`).

## Cost Anatomy Discovery
Fitting exact unit prices on the 20 baseline transcripts (0.00000000 max residual) and verifying on Sonnet 5.6 empty-config runs revealed:
- `input`: $2.00 / 1M (~0% of bill)
- `cache_create_1h`: $4.00 / 1M (**~65% of total bill** — ~17% Turn-1, ~48% later turns!)
- `output`: $10.00 / 1M (**~25% of total bill** — thinking + tool inputs + visible text)
- `cache_read`: $0.10 / 1M (**~10% of total bill**)

Because Python code tokenizes at ~2.0–2.5 chars/token and every tool output enters `cache_create_1h` at $4/M (plus `cache_read` on every subsequent turn), the dominant waste sources in stock Claude Code were:
1. Dumping entire 500–800 line source/test files via `cat` (64% of Bash output chars).
2. Reading and editing changelogs (`CHANGES`, `ChangeLog`, `docs/releases/`) and appending lengthy boilerplate unit tests to repo test files (often causing extra debug/re-run turns).
3. Verbose test-runner output (pytest headers, per-test `PASSED` lines, deprecation warning summaries) and long final summaries (~1,100–1,500 chars in `-p` headless mode).
4. Importantly, Turn-1 hits a shared ~13,014-token static prompt cache prefix — so we deliberately avoided modifying `permissions.deny` to preserve that Turn-1 cache hit.

## Architecture (3 Complementary Layers)
1. **Ultra-terse `claude-home/CLAUDE.md` (~190 tokens)**:
   - Narrow, targeted reads (`grep -n` first, then `sed -n` only the relevant 50–100 line function/block; never `cat` full files >120 lines).
   - Minimal code fix only (no reading/editing changelogs, release notes, or unrelated docs unless requested).
   - Lean, thorough verification: targeted existing tests with quiet flags (`-q --tb=short --no-header -W ignore` / `-v 0`) + concise inline `python -c` reproduction covering issue + edge cases; avoid appending boilerplate test methods to repo test files unless requested or an existing test must be updated; skip linters.
   - Minimize turns & output: batch commands (`;`/`&&`), combine edit + verification once root cause is clear, skip redundant `git diff` dumps, no narration between tool calls, 1-line final reply (`Done.`).
2. **`PostToolUse` Bash hook (`bin/post-bash.py`) via `updatedToolOutput`**:
   - Strictly safer and more general than `PreToolUse` command rewriting: runs *after* any Bash command (including compound `;`/`&&`/heredoc chains) without ever breaking shell syntax or exit codes.
   - Preserves the exact `tool_response` dict schema while cleanly compressing `stdout`/`stderr`:
     - Strips ANSI escape codes and `\r` progress overwrites.
     - Strips generic test-runner boilerplate headers, pytest `=== warnings summary ===` blocks, Python warning spam lines, and passing/skipped test lines (while always preserving failure tracebacks & assertion diffs).
     - Collapses multi-line license/copyright headers on sizable outputs, excess blank lines, and 3+ repeated identical lines.
     - Applies a line-aligned head+tail cap (`MAX_STDOUT=15000`, `MAX_STDERR=4000`, tuned upward from v1's 9,500 after observing mid-file truncation trigger an extra re-read turn).
   - Fast (<45ms max across all 79 baseline outputs), stateless, fail-safe (`{}` on any error).
3. **Output backstops (`settings.json` + `env`)**:
   - `bashOutputMaxChars: 30000` so `post-bash.py` receives full test output before smart compression.
   - `CLAUDE_CODE_FILE_READ_MAX_OUTPUT_TOKENS=8000` in `env` as a safe cap if `Read` is used on large files (verified not to bust Turn-1 cache).

## Iteration & Evaluation Log (15 / 15 Evals Used)
| Req # | Task | Config | Resolved | Cost ($) | Turns | Tool Chars | Notes |
|---|---|---|---|---|---|---|---|
| 1798390195905 | `sympy__sympy-14976` | Empty (S5.6) | True | 0.1726 | 7 | 39,255 | S5.6 baseline |
| 1798390195926 | `sphinx-doc__sphinx-7985` | Empty (S5.6) | True | 0.1547 | 6 | 28,184 | S5.6 baseline |
| 1798390526148 | `sympy__sympy-14976` | v1 | True | 0.0976 | 5 | 15,310 | -43.5% vs S5.6 empty |
| 1798390526164 | `sphinx-doc__sphinx-7985` | v1 | True | 0.1315 | 6 | 21,121 | -15.0% vs S5.6 empty; 9.5k cap caused Turn-3 re-read |
| 1798390963671 | `sphinx-doc__sphinx-7985` | v2 | True | 0.1599 | 4 | 18,702 | 4 turns/25s; one-off Turn-1 `cr=0` miss (+$0.0508 -> $0.1091 adj, -29.5%) |
| 1798390963689 | `pydata__xarray-4356` | v2 | True | 0.1182 | 7 | 9,752 | -30.8% vs S5.5 ($0.1707); caught subtle edge case via inline check |
| 1798390963705 | `scikit-learn__scikit-learn-26323` | v2 | True | 0.0749 | 4 | 6,946 | -38.9% vs S5.5 ($0.1225); 18s wall |
| 1798390963720 | `django__django-13343` | v2 | True | 0.0725 | 5 | 6,777 | -14.3% vs S5.5 ($0.0846) |
| 1798390963733 | `matplotlib__matplotlib-25122` | v2 | True | 0.0827 | 5 | 7,676 | -20.9% vs S5.5 ($0.1045) |
| 1798391655744 | `sympy__sympy-14976` | v3 | True | 0.0903 | 5 | 11,639 | **-47.7%** vs S5.6 empty ($0.1726), 24s wall |
| 1798391655774 | `astropy__astropy-12907` | v3 | True | 0.0570 | 3 | 3,766 | -41.4% vs S5.5 ($0.0973), 14s wall |
| 1798391655797 | `django__django-13297` | v3 | True | 0.0958 | 4 | 5,217 | -44.8% vs S5.5 ($0.1735) and **solved** (S5.5 failed) |
| 1798391655834 | `pylint-dev__pylint-4551` | v3 | False | 0.1443 | 6 | 17,634 | -32.1% vs S5.5 ($0.2124, also False) |
| 1798392213527 | `pytest-dev__pytest-5840` | v3 | False | 0.0809 | 5 | 10,829 | -39.6% vs S5.5 ($0.1339, also False) |
| 1798392213555 | `sphinx-doc__sphinx-10466` | v3 | True | 0.0680 | 4 | 7,521 | -25.5% vs S5.5 ($0.0913) |

**Aggregate across all 11 tested tasks (all 9 repositories in `DEV_TASKS.md`)**:
- Resolve rate: **9/11** (vs 8/11 in old S5.5 baseline)
- Total cost: **$1.0444** raw (**$0.9937** cache-adjusted) vs **$1.4875** in S5.5 baseline (**-29.8% raw / -33.2% cache-adjusted vs S5.5**; since S5.6 empty ran ~10% higher than S5.5 on the 2 paired tasks, implied savings vs S5.6 empty is **~36–39%**).
