# rtk-cost-study

[中文](README.md) | English

Does RTK really lower what Claude Code costs you? And can AI models write a config that saves more?

The final here was **preregistered**: what gets measured, how it is judged and what counts as a saving were public in this repo before it ran. Results are published whatever they say.

- Rules for the final: [prereg/DESIGN.en.md](prereg/DESIGN.en.md) (translation; the [Chinese original](prereg/DESIGN.md) is the version that was frozen before the run)
- Rules for the 70-bug rematch: [prereg/EXTRA.en.md](prereg/EXTRA.en.md). Written after the final's results were known and before the rematch ran, and published only afterwards, so the rematch is **not** preregistered in public.
- Bugs: SWE-bench Verified (pinned revision), graded with the official evaluation script.
- Agent: Claude Code 2.1.358 with Claude Sonnet 5.6.

## Results
Per-bug cost and outcome: [results/final30.csv](results/final30.csv) (final, 180 runs) and [results/extra70.csv](results/extra70.csv) (rematch, 630 runs). `resolved` is 1 when the official tests pass. Costs are at API list prices; the runs used a subscription, so nobody paid these exact amounts. Brackets are 95% intervals from a bootstrap paired by bug. Only an interval entirely below zero counts as a saving.

| Config | Final, 30 bugs: cost / fixed | vs default | Rematch, 70 new bugs: cost / fixed | vs default |
|---|---|---|---|---|
| Default | $4.11 / 28 | | $10.00 / 62 | |
| RTK 1.4.0 | $4.14 / 28 | +0.8% [−5.9, +8.5] | $9.83 / 64 | −1.7% [−6.9, +3.8] |
| Lower output limit only | $4.13 / 27 | +0.5% [−6.7, +7.6] | not run | |
| Written by Claude Opus 5.6 | $1.86 / 28 | **−54.8%** [−59.9, −49.1] | $4.24 / 63 | **−57.6%** [−61.4, −53.6] |
| Written by Gemini 4 neon | $2.85 / 28 | **−30.7%** [−37.3, −22.5] | $6.12 / 62 | **−38.8%** [−43.2, −34.4] |
| Written by GPT-6.3 Astra | $2.98 / 28 | **−27.4%** [−35.7, −19.4] | $6.89 / 66 | **−31.1%** [−35.3, −26.7] |
| Winner, tools off only | | | $7.06 / 62 | −29.4% |
| Winner, CLAUDE.md only | | | $6.72 / 64 | −32.8% |
| Default on Haiku 5.5 | | | $0.61 / 56 | −93.9%, 6 fewer fixed, quality in doubt |
| Winner on Haiku 5.5 | | | $0.32 / 54 | −96.8%, 8 fewer fixed, out |

Things to know before quoting these numbers:
- **The savings have a price.** All three CLAUDE.md files say not to write new tests. In the final, the default wrote or changed tests in 28 of 30 bugs, Claude's config in 1, Gemini's in 3, GPT's in 0. The official grading does not look at that.
- **The final had a loophole.** The "lower output limit" group sends exactly the same first request as the default, so the two could reuse each other's cache and both bills came out about $0.30 too low. With that added back, the top three keep their order and save more (Claude −57.5%, Gemini −35.3%, GPT −32.3%), and RTK moves from 0.8% above the default to 5.3% below it [−10.6, +0.3], which still includes zero. The rematch dropped that group.
- **These are short tasks.** In the final the default needed a median of 6 model turns per bug (4 to 11). Long sessions may behave differently.
- **Cost source.** Four rematch runs ended without a cost reported by Claude Code and were rebuilt from token usage and list prices (`cost_source` = `floor_rebuilt`).
- One run per bug per config, one agent, two models. Do not generalize to other agents or models.

## What is in here
| Path | What it does |
|---|---|
| `prereg/` | Rules, audits before the final, and hashes of every submitted config |
| `arms/` | The configs: A0 default, A2 RTK, Z lower output limit, C Claude, G GPT, M Gemini; CT and CM are the winner split in two, H0 and HC are the Haiku groups |
| `plans/` | Which bugs, in which order |
| `run.sh`, `meta.py` | One run: Claude Code in a host sandbox, commands executed inside the bug's image filesystem |
| `grade.py` | Grading with the official script |
| `analyze_final.py`, `analyze_extra.py` | Statistics; the one for the final was written before any result was seen |
| `selfcheck.py` | Environment check: the reference fix must pass and an empty patch must fail |

The RTK arm in `arms/A2/` is the unmodified output of the official installer. If you spot a setup error, please open an issue.

Comments and commit messages are mostly in Chinese.

## Interests
The author co-wrote a course paper on token-saving tools for CSCI 566, and this experiment is also a video. Claude Opus organized the runs, wrote the code and made the video, and it is the same model as contestant C. A script decides the winner from bills and official tests; the model does not score anything. Not affiliated with Anthropic, OpenAI, Google or RTK.
