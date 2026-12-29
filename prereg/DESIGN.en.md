# Preregistration v3 · Three AIs write money-saving configs, compared with RTK on the bill (small version)

> Translation added on 2026-12-29, after the final. The frozen version is the Chinese original, [DESIGN.md](DESIGN.md). If they differ, the original wins.

Finalized 2026-12-27 and published before the warm-up and the design window. Replaces [v2](DESIGN_v2.md) (published 2026-12-10/11).

## Why it changed
- **Size.** v2 needed about 1,465 runs, more than the subscription quota allows. v3 needs about 230 new runs.
- **Versions.** RTK, Claude Code and Claude Sonnet all had new releases, so everything moved to the new ones.
- **What was known when the rules changed.** v2 had only run 40 pilot runs, 20 baseline runs on development bugs and 10 mechanism checks. Differences between groups in the pilot (cost, fixes) stayed sealed, and whoever changed the rules had not seen them; only the pooled cost, its spread (SD of the paired log cost ratio 0.25) and throughput were seen. That data is not merged into v3 and is published along with the results.
- **Prior.** The author's earlier course paper tested an older RTK in another agent (pi): command output down 71%, estimated cost of the whole task down about 2.6%, interval including zero. JetBrains and others also measured that RTK saves essentially nothing on Claude Code.

## Questions
1. Three AIs each write a config for Claude Code. Which one lowers the total bill for fixing bugs without fixing fewer?
2. Do they beat RTK, and do they beat a one-line setting that ships with Claude Code?
3. How far is the saving RTK reports from the change on the bill?

## Fixed conditions
- Worker: Claude Code 2.1.358 (hash in `pinned/`) with `claude-sonnet-5-6`, subscription login, local sandbox, no web lookups. At most 200 turns and 60 minutes per run; hitting a limit or a config crash counts as not fixed, and the cost still counts. The working environment is offline. Background tasks in Claude Code are off for every group (the warm-up showed that after a fix it would push the whole test suite to the background and wait until the 60-minute limit).
- Bugs: SWE-bench Verified, graded with the official script. Pools use the v2 split (`split.json`, seed 20261210).
- Cost: the list-price equivalent reported by Claude Code. The runs used a subscription, so this is not money actually paid.
- At most 3 runs at once. Only rate limits, login failures and server errors reported by Claude Code itself are voided and rerun, with counts and cost published per group; a config that crashes on its own counts. Runs killed without a final bill get a lower bound rebuilt from per-request usage, and are marked.

## Six groups
| Group | What it is |
|---|---|
| A0 | Default, nothing added |
| A2 | RTK v1.4.0, official musl release, exact output of `rtk init -g --auto-patch` |
| Z | Only `BASH_MAX_OUTPUT_LENGTH=10000` (default 30,000) |
| C | Config written by Claude Opus 5.6 (using Claude Code) |
| G | Config written by GPT-6.3 Astra (using omp) |
| M | Config written by Gemini 4 neon (using Antigravity) |

The three designers used different tools. That affects how they wrote their configs and is a variable we did not equalize.

## Steps
1. **Warm-up, 5 runs**: 2 bugs outside every pool; A0 and A2 twice each, Z once. Only to confirm the new versions run. Not counted.
2. **Design window**: all three start together, 6 hours, 15 evaluations each, development bugs only (20). Same brief, documents and scaffolding, nobody answers questions. Each one writes down its predicted saving when it submits. The default baseline on development bugs reuses 20 runs from 12-11 on the older version, and the brief says so; anyone who wants a new baseline can spend evaluations on an empty config.
3. **One stop, to look at quota only**: after the first 50 runs, read the subscription usage and decide whether and when to run the final. Rules and bugs do not change here.
4. **RTK is installed the official default way** (changed 12-28, before the final): the plan was to invite the RTK maintainers to check the setup and wait 3 days. The invitation was never sent and this step was dropped. If someone shows afterwards that A2 was installed wrong, we will say so publicly and rerun A2.
5. **Submission check**: automatic scan, audits by the other two models, and a human review. A violation forfeits and is made public. Hashes of the three submissions are published before the final and nothing changes after that.
6. **Final, 180 runs**: 30 bugs drawn by seed from the 150 held-out ones (list in `plans/final30.json`), one run per group per bug, the six groups of a bug back to back in random order.

Before the contest (12-27), GPT-6.3 Astra reviewed the rules and the runner in a separate session, and its findings led to fixes in voiding, limit handling, patch extraction, network isolation, submission checks and queueing. The contestants never saw that review. The commit with the fixes (6aade3c, 10:49:17) came 58 seconds after the design window opened (10:48:19); the window used that version, and no trial run had produced a result yet. The warm-up actually took 8 runs: 5 planned, and 3 more to track down a hang and verify the fix.

Added before the final started (12-28): hashes of the three submissions and the other groups in `submissions.sha256`, audits and rulings in `audits/`, and the statistics program for the six groups, `analyze_final.py` (resampling paired by bug, not stratified by repository). None of the final had run at that point.

There is no separate smoke test. Whether a config crashes is for its designer to find out within the 15 evaluations.

## How it is judged
- **What is compared**: a group's total cost over 30 bugs divided by the default's. The cost of unfixed bugs counts.
- **Guardrail**: compared with the default, a net loss of 4 or more fixed bugs is out; a net loss of 2 or 3 is marked "quality in doubt".
- **Saves money**: the 95% interval of the total cost ratio (bootstrap paired by bug, 20,000 draws) lies entirely below 1, and the group is not out.
- **Winner**: the group with the lowest total cost among those that are not out and save money. Any group whose direct comparison with it has an interval including 1 shares first place. If no group saves money, there is no winner. "Beats RTK" is judged only by the direct comparison with A2.
- **RTK's own number**: it reports how many command-output tokens it removed, while the bill covers the whole task. The two are shown side by side and described as different quantities.
- **No correction for multiple comparisons**, so treat these as contest results.

## What this can and cannot show
- Going by the spread in the pilot, 30 bugs give an interval of roughly ±10%. A saving above 10% will show; a few percent will not, and we can only say "could not tell".
- Fix rates are a rough guide: one or two bugs out of 30 can easily be luck.
- One run per bug per group. It speaks for this version, these bugs and this way of working.
- For why RTK does or does not save, we rely mainly on the larger breakdown in the author's paper. Here we only compare RTK's own log with the bill.

## Publication
Raw conversation streams, command logs, bills, patches, grading results and the full process of the three designers will be published whatever the outcome (login information removed first).

## Interests
The author is one of the authors of the CSCI 566 paper, and the experiment becomes a video. Claude Opus organizes the contest, writes the programs and makes the video, and it is the same model as contestant C. A program decides the outcome from bills and official tests; the model does not score. Not affiliated with Anthropic, OpenAI, Google or RTK.
