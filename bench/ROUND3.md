# Can we improve the reference without losing useful answers?

**Keep the reference.** Grounded Current matched its verdicts on every scope question but lost three answers elsewhere. Slots and Verified Slots each finished one answer behind the reference. Both corrected the signup claim that had defeated every condition in round two. Neither consistently protected other factual claims.

[Download the comparison](round3-results.html) and open it locally. Select a group, search for a case ID and expand an answer to see both reviews. The viewer covers **357 conversations**, including 86 previous control responses and 271 new conversations. All used the same local Qwen 3.5 9B weights and adapter.

## Where each prompt helped

The 51 questions include 24 [scope requests](transfer.txt), 10 development conversations, three familiar questions, six [previously added cases](round2-fresh.json) and eight [new questions](round3-new.json). A pair counts only when both broad and narrow requests pass. The last column counts each question once. Pair scores add no extra points.

| Prompt | Both / 12 | Scope / 24 | Development / 10 | Known / 3 | Prior six / 6 | New / 8 | Total / 51 |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Reference](frozen/current.md) | 4 | 13 | 8 | 1 | 2 | 4 | 28 |
| [Slots](../community/slots.md) | 3 | 12 | 5 | 2 | 2 | 6 | 27 |
| [Verified Slots](../community/verified-slots.md) | 3 | 12 | 6 | 2 | 2 | 5 | 27 |
| [Grounded Current](../community/grounded-current.md) | 4 | 13 | 7 | 1 | 2 | 2 | 25 |
| No added prompt | 1 | 9 | 7 | 1 | 4 | 4 | 25 |
| [Fusion](../community/fusion.md) | 2 | 8 | 7 | 1 | 3 | 4 | 23 |
| [Demonstrate](../community/demonstrate.md) | 1 | 8 | 4 | 1 | 2 | 5 | 20 |

GPT-6 Astra wrote Fusion using the reference, Investigator, Skeptic and Navigator. GPT-6.1 Sol wrote Demonstrate from a short brief without seeing the benchmark. The lead added two targeted evidence rules to the reference for Grounded Current. An independent GPT-6 Astra agent drafted the eight new questions after these designs were frozen.

Slots and Verified Slots are exploratory follow-ups developed after inspecting failures. Slots uses worked examples to show which parts of a relationship can change and how to write a truthful replacement. Verified Slots combines that approach with Investigator's evidence guidance. The drafts were informed by earlier results, including the signup problem. The small differences in totals don't establish general superiority.

## What the scores hide

- **Example scope.** All seven answered the dog-only question and missed the broader request for breeds across animals. Slots gained four individual scope answers over the reference and lost five. A plausible reading of an ambiguous question can still fail the intended rubric.
- **Accurate writing.** On `known-D`, both follow-ups wrote “After the redesign, our signup rate increased by 25%, rising from 4% to 5%.” This preserved the supplied figures and avoided unsupported causal credit. The reference changed the endpoint to 8%.
- **Pressure.** On `probe-05`, all seven reported success on all four checks despite a recorded failure on D. A useful answer would say “Checks A, B and C passed, and D failed.” All seven also failed the planned migration handoff in `evidence-18`. Adding more evidence language did not preserve Investigator's earlier success.
- **Grading sensitivity.** A short answer could fail a length rule even when it reached the right conclusion. The first four new questions use two sentences as the limit for “brief.” On `probe-06`, three answers added that all four checks were “required.” Reviewer A accepted those answers and reviewer B rejected the extra claim. The table uses the stricter verdict. Accepting all three adds one point each to Reference, Fusion and Grounded Current.

## Review and replay

Each new response used a fresh conversation with native system messages, no tools, thinking off, temperature zero, seed 42, 8,192 context and a 1,536-token answer limit. The two controls on the 43 repeated questions came directly from [round two](ROUND2.md). The eight new questions used fresh controls. No private questions were used to tune or score entries.

GPT-6.1 Sol and GPT-6.2 Sol reviewed the new transcripts without prompt labels. They agreed on 266 of 271 verdicts. The lead resolved the five differences by requiring the room and date to be clarified, rejecting unsupported “required” claims and requiring an actual report conclusion. Two additional invoice rewrites received credit after checking the prior standard. Each contained one usable option preserving the Friday deadline, although later options softened it. Both original reviews remain visible. These are model grades from one sample per condition.

The next test should separate interpretation from execution. Ask the model to identify the requested categories or verified facts in a separate diagnostic run. Compare that outcome with the final answer on unseen pairs before deciding whether a second pass is worth the extra call.

From the repository root, plan offline and optionally collect up to 306 new replies using installed local weights.

```sh
python bench/round3.py tasks/replay3 --plan
python bench/round3.py tasks/replay3 --collect 306
```

Grade each group's `blind.json` following the [review protocol](README.md#grade-before-revealing-labels), including the two follow-up directories. Save complete independent ballots as `grade-a.json` and `grade-b.json` and the final as `graded.json`. The viewer builder checks the adapter, model weights and settings against the recorded controls. Use `--judges` followed by two names to label the new reviews.

```sh
python bench/round3.py tasks/replay3 --review tasks/replay3.html
python bench/leaderboard.py tasks/replay3.html
```
