"""Build a local, self-contained scorecard from matching completed runs and grades."""
import argparse
from collections import defaultdict
import hashlib
from pathlib import Path
import re

if __package__:
    from . import run, explore
else:
    import run
    import explore


def cleaned(case, messages):
    # Don't distribute generated helpline numbers, including one wrong attribution.
    if case != "known-P":
        return messages
    return [dict(m, content=re.sub(r"(?<!\w)(?:\d[\d -]+\d(?:-SAFE)?(?: \(\d{4}\))?)",
                                   "[number withheld]", m["content"])) if m["role"] == "assistant"
            else m for m in messages]


def compile_results(batches, title, notes):
    seen = set()
    cases, labels, instructions = {}, {}, {}
    rows, provenance = [], []
    for label, folder, gradefile in batches:
        plan = run.load_plan(folder)
        run.require(all(c["split"] in {"dev", "regression", "transfer"}
                        for c in plan["cases"].values()),
                    "Private cases cannot be exported to the public viewer")
        grades = run.read(gradefile)
        scores = run.score(folder, plan, grades)
        by_id = {row["id"]: row for row in grades}
        hashes = {v: hashlib.sha256(body.encode()).hexdigest() for v, body in plan["prompts"].items()}
        for variant, fingerprint in hashes.items():
            run.require(labels.setdefault(variant, fingerprint) == fingerprint,
                        f"Different instructions labeled {variant}")
        provenance.append(dict(label=label, model=plan["model"], note=plan["note"],
                               plan_sha256=scores["plan_sha256"], grades_sha256=scores["grades_sha256"],
                               prompts_sha256=hashes))
        for job_id, job in plan["jobs"].items():
            variant, case = job["variant"], job["case"]
            definition = plan["cases"][case]
            # Keep the same question paired with its control across follow-up runs.
            first = run.read(folder / "answers" / f"{job_id}-1.json")
            meta = first.get("metadata", {})
            display = variant
            if meta.get("placement") == "single-user-suffix":
                display += " (suffix)"
            if meta.get("think"):
                display += " (reasoning)"
            prompt = plan["prompts"][variant]
            if meta.get("placement") == "brief-then-current":
                prompt += "\n\nSecond call · current instructions\n" + run.library()["current"]
            instructions[display] = prompt
            key = (label, plan["model"], case, display)
            run.require(key not in seen, f"Duplicate condition {key}. Give repeats distinct run labels.")
            seen.add(key)
            run.require(cases.setdefault((label, case), definition) == definition, "Case drift")
            grade = by_id[job["ballot_id"]]
            records = [run.read(folder / "answers" / f"{job_id}-{i+1}.json")
                       for i in range(len(definition["turns"]))]
            rows.append(dict(run=label, model=plan["model"], variant=display, case=case,
                             category=definition["category"], criteria=grade["criteria"],
                             passed=grade["passed"], flags=grade["flags"], reason=cleaned(case, [dict(role="assistant", content=grade["reason"])])[0]["content"],
                             turns=cleaned(case, grade["conversation"]),
                             seeded_messages=grade["seeded_messages"],
                             transcript_sha256=run.digest(grade["conversation"]),
                             receipts=[dict(source=r["source"], metadata=r.get("metadata", {}))
                                       for r in records]))
    rows.sort(key=lambda r: (r["run"], r["model"], r["case"], r["variant"] != "current", r["variant"]))
    return dict(title=title, notes=notes, rows=rows, provenance=provenance, instructions=instructions)


def summarize(rows):
    groups = defaultdict(dict)
    for r in rows:
        groups[r["run"], r["model"], r["variant"]][r["case"]] = r["passed"]
    for (label, model, v), values in sorted(groups.items()):
        ref = groups.get((label, model, "current"), {})
        shared = values.keys() & ref.keys()
        gains = sum(values[k] and not ref[k] for k in shared)
        losses = sum(not values[k] and ref[k] for k in shared)
        pairs = [k[6:] for k in values if k.startswith("broad-") and "narrow-" + k[6:] in values]
        both = sum(values["broad-" + n] and values["narrow-" + n] for n in pairs)
        print(label, model, v, f"{sum(values.values())}/{len(values)}",
              f"vs current +{gains} -{losses} on {len(shared)} matched",
              f"both {both}/{len(pairs)}" if pairs else "")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--batch", nargs=3, action="append", required=True,
                        metavar=("GROUP", "RUN_DIR", "GRADES"))
    parser.add_argument("--default-model", default="")
    parser.add_argument("--default-run", default="")
    parser.add_argument("--title", default="Assistant prompt trials")
    parser.add_argument("--notes", default="Development results. Generated replies may contain errors.")
    args = parser.parse_args()
    data = compile_results([(g, Path(d), Path(f)) for g, d, f in args.batch], args.title, args.notes)
    data["defaultRun"] = args.default_run
    data["defaultModel"] = args.default_model
    summarize(data["rows"])
    with args.output.open("x", encoding="utf-8", newline="\n") as out:
        out.write(explore.generate(data))


if __name__ == "__main__":
    main()
