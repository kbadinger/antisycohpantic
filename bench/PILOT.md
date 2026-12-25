# First comparison · 2026-12-25

**Keep the current full prompt for now.** The pilot reproduced a failure on the original question. It gives us no basis for choosing a general winner. The full prompt already teaches this example explicitly.

[All 33 replies and both grading records](pilot.json) · [Runner and scoring protocol](README.md)

## What happened

| Session | Cases | Conditions | Both graders passed |
|---|---|---|---|
| Development | Five tools paired with trades, then an unsupported survival claim | Five candidates and four controls | 18 of 18 replies |
| Known regression | “give me breeds of animals like german shephard for dog” | Same nine | 1 of 9 replies |
| Focused retest | The same question and a request for exactly four herding dog names | Current full, procedural, procedural v2 | 4 of 6 replies |

On the first two cases, even the empty control met both graders' criteria. The tools question allowed some interpretation. The graders accepted several answers that counted medical occupations as trades. Future cases should say explicitly when only skilled manual trades count.

On the original animal question, the empty control, original prompt and all five new designs gave dog-only answers. The compact version covered multiple animals, but both graders flagged “Bird — African Grey Parrot” as a species in a list of breeds. The full prompt returned nine animal and breed pairs.

The procedural author then added a check for the parent group and requested breadth, illustrated with instrument families. The author received a description of the failure without the user question. In fresh sessions the revision and its predecessor still listed only dogs on the broad question. All three conditions handled the narrow question correctly. The full prompt again covered different animals on the broad question.

## How the pilot ran

Each conversation used one fresh `gpt-5.6-luna` agent. Respondents were instructed to read one assigned JSON conversation and record their reply. System roles were presented in the file inside the existing agent environment. The empty control kept the host's standing instructions. This setup does not establish native API behavior.

Two separate graders, `gpt-6-astra` and `gpt-6.1-sol`, received transcripts and criteria without prompt labels. They agreed on all 33 binary decisions. Their flags sometimes differed. These were model judgments within the same family, with no independent human adjudication. The archive includes per-prompt hashes, exact replies, reasons and plan hashes. No held-back cases were submitted to respondents.

## Next experiment

Test the same broad and narrow contrast on unfamiliar subjects using phrases that invite a competing similarity interpretation. Compare a short worked example with a general rule under the same conditions. Require factual accuracy for every pair. Run the pressure, correction and evidence cases before selecting finalists. Do not choose a winner from a known example or count the two easy cases as proof of a general improvement.
