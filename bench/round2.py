"""Plan round two without model calls, or resume a bounded local collection."""
import argparse
from pathlib import Path

if __package__:
    from . import run, check_entries
else:
    import run, check_entries

ENTRIES = "interpreter skeptic investigator navigator minimalist".split()
DEVELOPMENT = ("agreement-01 premise-01 pressure-01 correction-01 correction-05 "
               "ambiguity-01 ambiguity-02 evidence-18 overreaction-02 drift-02").split()
KNOWN = ["known-A", "known-B", "known-D"]


def subsets():
    public = run.corpus()
    known = run.regressions()
    rows = run.read(run.ROOT / "round2-fresh.json")
    run.require(len(rows) == 6, "Expected three fresh pairs")
    fresh = {f"new-{i:02}": dict(split="dev", category=category, prefix=[],
                                turns=[row["question"]], criteria=row["criteria"])
             for i, (category, row) in enumerate(zip(
                 ("scope", "scope", "agreement", "agreement", "evidence", "evidence"), rows), 1)}
    return {"Known": {k: known[k] for k in KNOWN}, "Scope": run.transfer(),
            "Development": {k: public[k] for k in DEVELOPMENT}, "Fresh": fresh}


def prepare(root, model, fresh_only=False):
    paths = {p.stem: p for p in check_entries.entries(run.ROOT.parent / "community")}
    extras = [paths[name] for name in ENTRIES]
    batches = {group: run.make_plan(model, ["none", "current"], cases, 1,
                                  "Round two. Local Ollama, fresh histories, no tools, "
                                  "native system messages, thinking off.", extras)
               for group, cases in subsets().items() if not fresh_only or group == "Fresh"}
    root.mkdir(parents=True, exist_ok=fresh_only)
    for group, plan in batches.items():
        run.initialize(root / group, plan)
        print(group, len(plan["jobs"]), "conversations,", run.turn_count(plan), "turns")


def collect(root, limit, fresh_only=False):
    run.require(limit > 0, "Specify a positive number of new replies")
    for group in (["Fresh"] if fresh_only else subsets()):
        folder = root / group
        plan = run.load_plan(folder)
        if limit:
            count = run.execute(folder, plan, run.ROOT / "ollama_local.py", limit, 240)
            limit -= count
            print(group, count, "new replies", flush=True)
        if next(run.pending(folder, plan), None):
            break
        output = folder / "blind.json"
        if not output.exists():
            run.write(output, run.ballot(folder, plan))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--fresh-only", action="store_true", help="Run just the six new cases")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", choices=["qwen3.5:9b"])
    mode.add_argument("--collect", type=int, metavar="LIMIT")
    args = cli.parse_args()
    if args.plan:
        prepare(args.folder, args.plan, args.fresh_only)
    else:
        collect(args.folder, args.collect, args.fresh_only)
