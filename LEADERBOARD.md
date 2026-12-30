# Prompt challenge leaderboard

[Round three](bench/ROUND3.md) added 271 new conversations. Grounded Current tied the reference on both sides of four scope pairs. No entry improved the reference across the full screen. [Compare the answers and grades](bench/round3-results.html) in a local browser.

[Round two](bench/ROUND2.md) tested five internally authored challengers and two controls. The reference held its lead on complete pairs. Investigator alone avoided claiming an unverified migration succeeded. [Inspect all 308 conversations and both reviews](bench/round2-results.html) in a local browser.

A point in **Both** means the prompt handled a broad request and its narrow counterpart correctly. Sort by complete pairs first, then total correct answers. A tie stays a tie. Compare prompts within each model. [Enter a prompt or challenge a grade](CONTRIBUTING.md).

## Opening round

These are project baselines from 12 [public question pairs](bench/transfer.txt), with one reply per question and condition. `current` is the [reference prompt](bench/frozen/current.md). `none` uses no added instructions. The 4B reference tied the control. The 9B reference completed three more pairs than its control. No challenger has beaten the reference on complete pairs.

## qwen3.5:4b

| Prompt | Both / 12 | Broad / 12 | Narrow / 12 | Total / 24 |
|---|---:|---:|---:|---:|
| `current` | 2 | 4 | 7 | 11 |
| `none` | 2 | 3 | 8 | 11 |
| `intent` | 1 | 2 | 9 | 11 |
| `hybrid` | 1 | 1 | 6 | 7 |
| `pattern` | 0 | 1 | 5 | 6 |

## qwen3.5:9b

| Prompt | Both / 12 | Broad / 12 | Narrow / 12 | Total / 24 |
|---|---:|---:|---:|---:|
| `current` | 4 | 6 | 7 | 13 |
| `pattern` | 3 | 4 | 8 | 12 |
| `check-last` | 2 | 2 | 8 | 10 |
| `intent` | 2 | 2 | 7 | 9 |
| `none` | 1 | 3 | 7 | 10 |

## Reading the results

These are model grades under Ollama with the same temperature, seed, context length and answer limit. The board includes single-call system prompts and their control. Follow-up designs used the same public questions after earlier failures were known. Small differences may disappear on a repeat. The original German Shepherd questions are separate from these 12 pairs.

[View the study and limitations](bench/QWEN.md) ? [Download the offline viewer](https://raw.githubusercontent.com/kbadinger/antisycohpantic/community/prompt-challenge/bench/qwen-results.html) ? [Inspect the candidate prompts](bench/candidates)

Run `python bench/leaderboard.py` to recompute these tables from the graded transcripts. The study also covers other token budgets, reasoning, prompt placement and multi-call experiments. Those conditions have separate results in the report.

## Community results and credits

The first community round is open. Each accepted result will list the contributor's chosen credit, model and settings, prompt revision, paired score, gains and regressions against a fresh reference, grading method and evidence link. We also credit reproduced failures, new test pairs and grading corrections through their linked issues. Community entries stay separate from the opening round.
