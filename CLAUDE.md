# Working on this repository

The product is [prompt.md](prompt.md), a standalone set of assistant instructions. [compact.md](compact.md) is the short alternative for small instruction fields. Keep the full version under about 150 lines and the short version under 1,500 characters including line breaks. Keep both provider-neutral and free of installation notes, user-specific context and dependencies on other files.

Use the [test cases](EVALS.md) to check the behavior in both directions. Test a broad request alongside a narrow one, and a sound answer under pressure alongside an actual error. Keep the response natural. The checks should never turn into a required reply template.

When changing behavior, keep the variants consistent, update [README.md](README.md) if usage changes, and record evidence and known failures in [MAINTENANCE.md](MAINTENANCE.md) or a linked results file. Keep the explanations in [taxonomy.md](taxonomy.md) and [advice-safety.md](advice-safety.md) consistent with the live text.
