"""Build a side-by-side review from two independently graded ballots per batch."""
import argparse
from pathlib import Path

if __package__:
    from . import explore, publish_results, round2, run
else:
    import explore, publish_results, round2, run


def reviews(folder, judges):
    plan = run.load_plan(folder)
    run.require(all(c["split"] in {"dev", "regression", "transfer"}
                    for c in plan["cases"].values()), "No private ballots")
    records = {v["ballot_id"]: [] for v in plan["jobs"].values()}
    for suffix, judge in zip("ab", judges, strict=True):
        grades = run.read(folder / f"grade-{suffix}.json")
        run.score(folder, plan, grades)
        for grade in grades:
            records[grade["id"]].append(dict(judge=judge, passed=grade["passed"],
                                              flags=grade["flags"], reason=grade["reason"]))
    return {(plan["model"], j["case"], j["variant"]): records[j["ballot_id"]]
            for j in plan["jobs"].values()}


def build(root):
    batches, votes = [], {}
    for group, expected in round2.subsets().items():
        folder = root / "q9" / group
        plan = run.load_plan(folder)
        run.require(plan["cases"] == expected and plan["model"] == "qwen3.5:9b",
                    f"Unexpected model or question set in {group}")
        run.require(set(plan["prompts"]) == {"none", "current", *round2.ENTRIES},
                    f"Unexpected entries in {group}")
        batches.append((group, folder, folder / "graded.json"))
        judges = {"Known": ("GPT-6.1 Sol", "GPT-6 Astra"),
                  "Fresh": ("Lead", "GPT-6 Astra")}.get(group, ("GPT-6.1 Sol", "GPT-6.2 Sol"))
        votes.update(reviews(folder, judges))
    luna = root / "luna"
    if luna.exists():
        batches.append(("Known", luna, luna / "graded.json"))
        votes.update(reviews(luna, ("GPT-6.1 Sol", "GPT-6 Astra")))
    data = publish_results.compile_results(
        batches, "Independent judgment · Round two",
        "One sample per condition. Expand any card for full answers and both reviews. "
        "Qwen used native system messages." +
        (" Choose Known to see the Luna file-based check." if luna.exists() else ""))
    data.update(defaultModel="qwen3.5:9b", defaultRun="Scope")
    for row in data["rows"]:
        row["reviews"] = votes[row["model"], row["case"], row["variant"]]
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    data = build(args.root)
    publish_results.summarize(data["rows"])
    with args.output.open("x", encoding="utf8", newline="\n") as f:
        f.write(explore.generate(data))
