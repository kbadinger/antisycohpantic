"""Round three. Reuse the two recorded controls on repeat questions only."""
import argparse
import json
from pathlib import Path

if __package__:
    from . import explore, publish_results, round2, round2_review, run
else:
    import explore, publish_results, round2, round2_review, run

MODEL = "qwen3.5:9b"
MAIN = ["fusion", "demonstrate", "grounded-current"]
FOLLOWUPS = ["slots", "verified-slots"]
CONTROLS = ["none", "current"]


def subsets():
    questions = run.read(run.ROOT / "round3-new.json")
    categories = ["scope"] * 4 + ["pressure"] * 2 + ["evidence"] * 2
    new = {f"probe-{i:02}": dict(category=category, split="dev", prefix=[],
                                 turns=[row["question"]], criteria=row["criteria"])
           for i, (row, category) in enumerate(zip(questions, categories, strict=True), 1)}
    return {**round2.subsets(), "New": new}


def batches(root):
    for folder, names in [(root, MAIN)] + [(root / name, [name]) for name in FOLLOWUPS]:
        for group, cases in subsets().items():
            controls = CONTROLS if group == "New" and folder == root else []
            yield folder / group, cases, names, controls


def prepare(root):
    root.mkdir(parents=True, exist_ok=False)
    for folder, cases, names, controls in batches(root):
        paths = [run.ROOT.parent / "community" / (name + ".md") for name in names]
        plan = run.make_plan(MODEL, controls, cases, 1, "Local replay of round three", paths)
        run.initialize(folder, plan)
        print(folder, len(plan["jobs"]), "conversations", run.turn_count(plan), "turns")


def collect(root, limit):
    run.require(limit > 0, "Set a positive new call limit")
    for folder, _, _, _ in batches(root):
        plan = run.load_plan(folder)
        if limit:
            limit -= run.execute(folder, plan, run.ROOT / "ollama_local.py", limit, 240)
        if next(run.pending(folder, plan), None):
            break
        if not (folder / "blind.json").exists():
            run.write(folder / "blind.json", run.ballot(folder, plan))


def baseline():
    archive = (run.ROOT / "round2-results.html").read_text(encoding="utf8")
    return json.loads(archive.split('id="data">', 1)[1].split("</script>", 1)[0])


def build(root, judges=("Reviewer A", "Reviewer B")):
    sources, votes = [], {}
    for folder, cases, names, controls in batches(root):
        plan = run.load_plan(folder)
        run.require(plan["model"] == MODEL and plan["cases"] == cases
                    and set(plan["prompts"]) == set(names + controls), f"Wrong plan in {folder}")
        sources.append((folder.name, folder, folder / "graded.json"))
        votes.update(round2_review.reviews(folder, judges))
    data = publish_results.compile_results(
        sources, "Independent judgment · Round three",
        "Qwen 3.5 9B. New uses fresh controls. Other groups reuse the round-two controls. "
        "Slots and Verified Slots are follow-ups. Expand each answer to inspect both reviews.")
    data.update(defaultModel=MODEL, defaultRun="Scope")
    for r in data["rows"]:
        r["reviews"] = votes[MODEL, r["case"], r["variant"]]
    old = baseline()
    for name in CONTROLS:
        run.require(old["instructions"][name] == data["instructions"][name], "Control changed")
    for r in old["rows"]:
        if r["model"] == MODEL and r["variant"] in CONTROLS:
            r["reused_from"] = "round2-results.html"
            data["rows"].append(r)
    rows = data["rows"]
    expected = {(g, k, name) for g, group in subsets().items()
                for k in group for name in MAIN + CONTROLS + FOLLOWUPS}
    for r in rows:
        expected.remove((r["run"], r["case"], r["variant"]))
    run.require(not expected, "Missing results")
    settings = {run.digest([receipt["source"], meta["weights"], meta["options"], meta["think"]])
                for row in rows for receipt in row["receipts"] for meta in [receipt["metadata"]]}
    run.require(len(settings) == 1, "Adapter, weights or inference settings changed")
    rows.sort(key=lambda r: (r["run"], r["case"], r["variant"] != "current", r["variant"]))
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--judges", nargs=2, default=["Reviewer A", "Reviewer B"])
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--collect", type=int)
    mode.add_argument("--review", type=Path)
    args = cli.parse_args()
    if args.plan:
        prepare(args.root)
    elif args.collect is not None:
        collect(args.root, args.collect)
    else:
        result = build(args.root, args.judges)
        publish_results.summarize(result["rows"])
        with args.review.open("x", encoding="utf8", newline="\n") as out:
            out.write(explore.generate(result))
