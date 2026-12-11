# Pre-registration v2 · RTK vs AI-designed configs vs a one-line setting

> English translation of `DESIGN.md`. If the two differ, the Chinese version (`DESIGN.md`) is authoritative. Translation pending review.

Status: finalized on 2026-12-10 after two rounds by three independent model reviewers (Fable, sol, Opus); disagreements settled 2-to-1. Pre-registration has two steps. Step 1 is published before the pilot. Step 2 is published before the main runs start and before unblinding; it only adds the pilot's measured precision and throughput, whether P1 runs, and the hashes of the three AI-designed configs.

## In one paragraph
Chinese-language coverage widely claims that RTK cuts Claude Code bills by 89%. In English, JetBrains and Quesma have already measured no saving. We first re-test RTK v1.3.0 on SWE-bench Verified (the incumbent) and break the bill down to show where a 90% cut in command output goes. Then Claude, GPT and Gemini each write a cost-saving configuration for Claude Code, and all of them compete against RTK and against a one-line built-in setting on the actual bill, with solve rate as a hard guardrail. In English we call the RTK part an independent re-test on a new version and a new benchmark, not a first.

## Fixed conditions
- Claude Code (version and binary hash pinned) with Claude Sonnet 5.5, subscription login, sandboxed on our machine. Commands run inside the task image's file system, where no credentials are visible. Graded with the official eval_script and the official log parser.
- At most 3 runs at once. Each run is capped at 200 turns and 60 minutes; hitting a cap counts as a failure and its cost still counts. When rate-limited we pause and resume.
- Cost = the price-equivalent cost Claude Code reports, computed from the four token types returned by the server.
- Task pool: SWE-bench Verified (revision 78f471bf…) tasks that pass an environment self-check (gold patch passes, empty patch fails), split with a fixed seed into: pilot 20, development 20, holdout (final) 150, main non-holdout 150, reserve (for P1) 50. The seed and the lists are published in step 1.

## Arms
- A0: stock Claude Code. A2: RTK v1.3.0, official default install (`rtk init -g --auto-patch`, official musl release asset, sha256 cdef8413…83163).
- Z (zero-cost): A0 + `BASH_MAX_OUTPUT_LENGTH=10000` (about a third of the 30,000 default), not tuned. Verified on the pinned version (2.1.345): when a command's output exceeds the limit, the full output is saved to a file and the model sees a preview of about 2 KB; it can read the file if it needs to.
- C / G / M: configurations designed by Claude, GPT and Gemini.

## 1. Incumbent: RTK vs stock (confirmatory)
- 300 pairs (150 non-holdout + 150 holdout; the latter run inside the final's blocks). Primary metric: total cost ratio θ = ΣA2/ΣA0 − 1, including failed runs; paired by task, bootstrap stratified by repository, 20,000 resamples.
- Verdict on the 95% CI [L, U]: L > 0 more expensive (clearly, if L > +5%); U < 0 cheaper (clearly, if U < −5%); whole interval within ±5% no difference; otherwise inconclusive. We always report whether a saving of more than 10% can be ruled out.
- Quality guardrail (95% CI of the paired difference in solve rate): Uq < 0 quality dropped (shown on the same screen); Lq > −5 percentage points no detectable drop; otherwise inconclusive. We say "cheaper without losing quality" only when the verdict is "cheaper" and the guardrail is in the second tier.
- Key secondaries: cost per solved task ratio; per-task geometric-mean ratio.

## 2. Bill breakdown (exploratory)
Command level (original and rewritten command, raw and filtered output, Claude Code truncation, hook health, bypass reruns), request level (four token types, context compaction), run level (cost, solved, turns, RTK's self-reported savings). A waterfall chart starts from RTK's self-reported number and steps down to the actual bill.

## 3. Challengers
- Designers: Claude (Claude Code), GPT (Codex), Gemini (agy), each on its own subscription, in one autonomous design session, with the same brief, scaffolding and offline snapshot of the official docs.
- Development: one shared 72-hour calendar window. Each designer gets 60 single-task evaluations (one config on one development task, run once), spent as it likes. Each evaluation returns the four token counts, cost, tool output size, solved or not, duration, errors, and the run transcript with hidden grading material removed. The A0 baseline on the 20 development tasks is shared. The only human input allowed is "continue, decide for yourself", and it is logged.
- Smoke test: 3 designers × 5 pilot tasks; only checks whether the config breaks; one fix allowed.
- Allowed (whitelist; everything else is forbidden): any hook event supported by the pinned version; generic CLAUDE.md; approved tool allow/deny fields; output-length and tool-timeout environment variables on the pre-registered whitelist (the run time limit itself cannot change); deterministic local processing.
- Forbidden: content aimed at specific tasks, repositories or patches; reading or modifying tests, grading or the task itself; network access (other than the Anthropic API); state or memory carried across tasks; changing the model, billing or metering; submissions over 50 KB or not plain source; a single hook run over 10 CPU seconds. Audit: automated scan, review by the two other designers' models, and human review; hashes frozen before the final. A violating arm forfeits, and this is disclosed.
- Final: 150 holdout tasks, one block per task; within a block the 6 arms (A0, A2, Z, C, G, M) run once each in random order, with arm names blinded.
- Outcomes:
  - Guardrail: compared with A0 on the same tasks, solving 8 or more fewer tasks eliminates the arm (it loses every title); 4 to 7 fewer earns an asterisk ("quality in doubt"). An arm's own crash or timeout counts as unsolved, and its cost counts.
  - "Saves money": the five comparisons (A2, Z, C, G, M each vs A0) form one family with Holm correction (family-wise error 5%); the upper bound of the ratio's interval must be below 1, and the arm must not be eliminated.
  - Ranking: pairwise comparisons with Holm correction; arms that cannot be separated are tied. "Beats RTK" uses only the direct comparison with A2. Having no winner is allowed. Point estimates and intervals are reported.
- Bets: several models are asked "how much does RTK save?" three times each, with and without web access; each designer states its expected saving when it submits. These are chats and don't count as runs.

## Run rules
- Every run gets a fresh config directory and working directory, with auto-memory and auto-update off. Arms in the same task block run back to back in random order. Only external infrastructure failures are voided (rerun in the same slot, reported per arm); an arm's own failures count.
- Versions: if a server-side change is suspected, we pause and check without looking at between-arm results. If it can't be resolved, we keep only complete blocks from the same-version period and report the periods separately.
- Blinded pilot: only variance, throughput and process checks are output; θ and the solve-rate difference stay sealed until unblinding.

## Scale
- P0 (1,465 runs; cap including reruns 1,500): pilot 40 + mechanism checks 10; development baseline 20; development evaluations 180; smoke 15; final 900 (including holdout A0/A2 300); non-holdout A0/A2 300.
- P1 (+160, decided by remaining quota before unblinding; overall hard cap 1,700 including reruns): extend the main comparison by 50 tasks to 350 pairs (100); A/A (A0 run again on 30 final tasks) 30; empty hook on 30 non-holdout tasks 30.
- P2 (not done): full A/A in the final, re-running the winner, a human baseline, a 200-task holdout, an Opus arm, long-session chains, re-running TokenTrial, API billing reconciliation.
- Order of cuts: empty hook → A/A → task extension → development feedback reduced to 40 → non-holdout reduced to 100 tasks (floor about 1,305 runs). If that is still not enough, we delay publication; the challengers, Z and the holdout set are never cut.

## Publication
Both pre-registration steps are published with timestamps in this public repository. We disclose that the author co-wrote the CSCI 566 paper. The RTK maintainers are invited to review the A2 configuration (without a reply, the official default is used). 1–2 weeks before release, the draft and data go to the RTK maintainers and to the authors of the JetBrains, Quesma and TokenTrial studies; any response is attached to the blog post. Results are published whichever way they go. Titles and thumbnails do not use words like "scam".

## Implementation details (registered with step 1; code in this repository)
- `run.sh <task> <arm> <slot>`: one run. Arm configs live in `arms/<arm>/` (A0 stock, A2 RTK, Z one-line setting, A1 empty hook; challenger configs use the same format).
- Same for every arm: `claude -p`, `--model sonnet`, `--max-turns 200`, 60-minute wall-clock kill, `--dangerously-skip-permissions` (inside the sandbox), WebSearch/WebFetch disabled (task answers are online, so nobody may look them up), claude.ai account connectors off, auto-memory and auto-update off. Claude Code's built-in skills and plugins are left as they are. Account-synced skills are also left alone (on this account only deep-research is loaded in addition); they are identical across arms and are removed from the retained data after each run.
- Claude Code runs in a sandbox on the host; commands go through `CLAUDE_CODE_SHELL_PREFIX` into the task image's file system (one private writable layer per run), where login credentials are not visible.
- Retained per run: full stream-json transcript and session log; command log (command text, start and end time, exit code); patch; official grading log and result; meta.json (four token types, price-equivalent cost, turns, model ID returned by the server, Claude Code version, loaded tools and skills); for A2, RTK's tracking and recall databases (output RTK elided is kept in the recall database). Not retained: the task working copy, which can be rebuilt from the image, and login credentials.
- Grading: SWE-bench Verified revision 78f471bf…, official eval_script, swebench 5.0.2's official parser, run on a fresh copy of the task file system.
- Environment self-check (`selfcheck.py`): for each task, the gold patch must pass and the empty patch must fail; the official test command is also run once without network to record the raw output size (used to define RTK's home turf: the 20% of tasks with the largest raw test output). Tasks that fail the self-check are excluded and listed.

## Task pools (registered with step 1, 12-11)
- Self-check: 494 of 500 tasks pass. Excluded: django-10097 and django-7530 (the empty patch also passes); requests-1724, -1766, -1921 and -2317 (the gold patch fails; tests depend on external web services). Per-task results in `prereg/selfcheck.jsonl`.
- The 4 tasks used in the earlier pilot (sympy-20590, django-11138, scikit-learn-25747, django-10097) are in no pool.
- Split with seed 20261210 (`split.py` → `prereg/split.json`): pilot 20, development 20, holdout (final) 150, main non-holdout 150, reserve 50, unused 101.
- RTK's home turf: the 99 tasks whose raw test output in the self-check is at least 21,825 bytes (the top 20% of tasks that pass the self-check).

## Schedule (planned)
- 12-11: self-check done → split published (step 1 final) → blinded pilot of 40 runs + mechanism checks → A0 baseline on the 20 development tasks.
- From 12-13: invite the RTK maintainers to review the A2 config (freeze 7 days after the invitation); the three designers start their 72-hour window.
- After the window: smoke test → step 2 (pilot precision, config hashes).
- After the freeze: final (900 runs) interleaved with the non-holdout main comparison (300 runs), about 1–2 weeks under subscription limits.
