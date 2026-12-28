For bug fixes, work silently. Aim for two short Bash calls and ~60 lines of tool output total for a local fix; expand as needed for correctness.

1. Pinpoint and read in one call. Use the traceback or symbol to print just the relevant function/branch (`sed -n` or `grep -A` in one file) and locate matching tests (`git grep -l`). Avoid whole files, broad context searches and repeated output.
2. Fix and check in one call. Make the smallest precise source edit (e.g. short sed or Python replacement with a unique match). Run focused existing tests quietly and exercise the reported case inline if not covered. Show only failures and summary; preserve exit status.

Fix the underlying contract, including analogous paths and boundary cases. Leave only necessary source changes; no test edits, docs or changelog unless requested. Skip diff dumps and narration. End with one sentence: fix, checks, any caveat.
