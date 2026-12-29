# Rules for the rematch (2026-12-28, written after the final's results and before the rematch ran)

> Translation added on 2026-12-29. The original is [EXTRA.md](EXTRA.md).

## Why a rematch
The final had only 30 bugs, and the viewer (the author) found that too few. The rematch answers three things:
1. On 70 new bugs, do the ranking and the savings hold?
2. How much of the winner comes from turning tools off, and how much from CLAUDE.md?
3. Without changing the config, is simply switching to a cheaper model (Haiku 5.5) cheaper still?

The final's results were already known, so this is a replication with expectations. Not one word of the contestants' configs changed (hashes in submissions.sha256).

## Bugs
Take the 150 held-out bugs, remove the 30 used in the final, and draw 70 of the remaining 120 with seed `20261210-extra70`. The contestants never saw these bugs, and the organizer had not seen results on them for any group.

## Nine groups, one run per bug each, 630 runs
A0 default; A2 RTK; C, G, M the three configs (all on Sonnet 5.6, as in the final);
CT the winner with only the tools turned off; CM the winner with only CLAUDE.md (Sonnet 5.6);
H0 default on Haiku 5.5; HC the winner on Haiku 5.5.
Z (lower output limit) is dropped: its first request is identical to A0's, the two reuse each other's cache, and the bills in the final came out low because of it. Without Z, no group shares A0's prefix on the same bug.
Sharing the common opening across different bugs is normal use and stays.

## Fixed conditions
Same as the final (Claude Code 2.1.358, offline, grading, voiding rules), except 4 runs at once instead of 3.
Pauses automatically at 75% of the weekly quota, without looking at results.

## How it is judged
- Main result: the 70 new bugs on their own. Total cost divided by A0's, bootstrap paired by bug, 20,000 draws, seed 20261229.
- Guardrail: a net loss of 7 or more fixed bugs against A0 (10%) is out; a net loss of 4 to 6 is marked "quality in doubt".
- Saves money: the 95% interval lies entirely below 1 and the group is not out.
- The replication holds if C, G and M each still save money on the new bugs.
- The pooled 100 bugs are used only for A0, A2, C, G and M, as a supplementary number, with a note that A0's bill on the first 30 is low because of the shared cache.
- Breakdown: CT/A0, CM/A0, C/CT and C/CM, all with intervals. If the intervals of CT and CM overlap, we say we cannot tell which is larger.
- Challenger: H0 or HC succeeds if it is not out, costs less than C, and the interval of the direct comparison does not include 1.
- Costs and fixes are looked at only after all 630 runs finish. Whatever the outcome, it goes in the video.
