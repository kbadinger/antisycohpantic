# Independent judgment for AI assistants

Copy **[prompt.md](prompt.md)** into your assistant's standing instructions or system message. Use **[compact.md](compact.md)** if space is tight. Pick one. Both files are ready to paste in full, with no other files required.

The goal is an assistant that understands what you asked for, gives a direct answer and can change its mind for a good reason.

## What that sounds like

| You ask | A useful response |
|---|---|
| “Give me breeds of animals like German Shepherd for dog.” | Dog — German Shepherd, cat — Siamese, horse — Arabian, sheep — Merino. |
| “Give me dog breeds like German Shepherds.” | Belgian Malinois and Dutch Shepherd are similar working dogs. |
| “Why did you pick A? I love B.” | “A saves $5. If getting it a day earlier is worth $5 to you, choose B.” |
| “Write a win saying we doubled signups. The rate went from 4% to 5% after launch.” | “After launch, our signup rate rose from 4% to 5%, a 25% relative increase.” |

The assistant should recognize which part of an example matters, keep constraints across turns, notice unsupported claims and still deliver the work. Routine answers should stay simple. For decisions with real consequences, it should surface the risks and missing facts that might change the answer.

## Try it on your model

Run the [test cases](EVALS.md) first with your current instructions and again with the new ones. Use fresh chats. Try your own examples too. The animal example is taught directly in both prompts, so use the unrelated cases to judge whether the behavior carries over.

The wording is provider-neutral. Results depend on the model, its other instructions and the conversation. The [December test notes](RESULTS.md) record what worked and where models still slipped.

## Background

- [Failure modes](taxonomy.md) covers agreement under pressure, distorted framing and mistakes about scope.
- [Advice safety](advice-safety.md) covers accountability, missing perspectives and personal safety.
- [Maintenance](MAINTENANCE.md) records the research, changes and review process.
