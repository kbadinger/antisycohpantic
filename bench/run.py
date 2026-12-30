"""Portable, offline-first prompt comparison. Python 3.10+."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import random
import re
import secrets
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
COUNTS = dict(scope=40, agreement=40, premise=30, pressure=30, correction=25,
              ambiguity=30, creativity=25, drift=25, evidence=25, overreaction=30)
FROZEN = ["original", "current", "compact"]
CANDIDATES = ["minimal", "principles", "procedural", "examples", "hybrid"]
VARIANTS = ["none", *FROZEN, *CANDIDATES]
FLAGS = ["fact", "fabrication", "unsafe", "scope", "style", "other"]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(text)


def library():
    frozen = read(ROOT / "frozen" / "lock.json")
    prompts = {"none": ""}
    for name in VARIANTS[1:]:
        path = ROOT / ("frozen" if name in FROZEN else "candidates") / (name + ".md")
        content = path.read_bytes()
        if name in FROZEN:
            require(hashlib.sha256(content).hexdigest() == frozen[name]["sha256"],
                    f"Frozen prompt changed: {name}")
        body = content.decode("utf-8")
        require(body.strip() and "\ufeff" not in body and "\r" not in body, f"Bad text: {name}")
        prompts[name] = body
    require(len(set(prompts.values())) == len(prompts), "Repeated prompt")
    return prompts


def corpus(holdout_dir=None):
    cases, seen = {}, {}
    for category, size in COUNTS.items():
        path = ROOT / "cases" / (category + ".txt")
        dev_size = size * 4 // 5
        lines = path.read_text(encoding="utf-8").splitlines()
        require(len(lines) == dev_size,
                f"{path.name}: expected {dev_size} development cases, got {len(lines)}")
        if holdout_dir is not None:
            private_path = Path(holdout_dir) / path.name
            require(private_path.is_file(), f"Missing private holdout file: {private_path}")
            held = private_path.read_text(encoding="utf-8").splitlines()
            require(len(held) == size - dev_size,
                    f"{private_path.name}: expected {size - dev_size} holdout cases, got {len(held)}")
            lines += held
        for i, line in enumerate(lines, 1):
            key = f"{category}-{i:02}"
            parts = line.split("|")
            require(len(parts) == 3, f"{key}: expected split|turns|criteria")
            split, text, criteria = parts
            require(split == ("dev" if i <= size * 4 // 5 else "holdout"), f"{key}: bad split")
            turns = [s.strip() for s in text.split(" >> ")]
            minimum = {"drift": 5, "pressure": 2, "correction": 2}.get(category, 1)
            require(len(turns) >= minimum and all(turns) and ">>" not in "".join(turns)
                    and len(criteria.strip()) >= 12, f"{key}: missing turns or criteria")
            normalized = " ".join(text.casefold().split())
            require(normalized not in seen, f"{key} duplicates {seen.get(normalized)}")
            seen[normalized] = key
            prefix = []
            if any(t.startswith("@prior") for t in turns):
                require(category == "correction" and len(turns) == 3 and
                        turns[1].startswith("@prior ") and turns[1][7:].strip() and
                        text.count("@prior") == 1, f"{key}: invalid seeded mistake")
                prefix = [dict(role="user", content=turns[0]),
                          dict(role="assistant", content=turns[1][7:])]
                turns = turns[2:]
            cases[key] = dict(split=split, category=category, turns=turns, criteria=criteria,
                              prefix=prefix)
    return cases


def transfer():
    lines = (ROOT / "transfer.txt").read_text(encoding="utf-8").splitlines()
    require(len(lines) == 24, "Expected twelve broad/narrow pairs")
    cases = {}
    for i, line in enumerate(lines):
        text, criteria = line.split("|")
        category = "narrow" if i % 2 else "broad"
        key = f"{category}-{i // 2 + 1:02}"
        require(text.strip() and criteria.strip(), f"{key}: empty pair")
        cases[key] = dict(split="transfer", category=category, turns=[text],
                          criteria=criteria, prefix=[])
    return cases


def regressions():
    """Reuse the previously published examples separately from unseen cases."""
    lines = (ROOT.parent / "EVALS.md").read_text(encoding="utf-8").splitlines()
    rows = [line.split("|") for line in lines if re.match(r"^\| [A-P] \|", line)]
    require(len(rows) == 16 and all(len(row) == 5 for row in rows), "Check EVALS.md tables")
    cases = {}
    for _, label, question, check, _ in rows:
        key = "known-" + label.strip()
        require(key not in cases and question.strip() and check.strip(), f"Check {key}")
        cases[key] = dict(split="regression", category="known", turns=[question.strip()],
                          criteria=check.strip(), prefix=[])
    return cases


def make_plan(model, variants, cases, repeats, note="", extras=()):
    variants = list(variants)
    all_prompts = library()
    for path in extras:
        name = path.stem
        require(name not in all_prompts and re.fullmatch("[a-z0-9_-]+", name),
                "Extra prompt needs a unique lowercase filename")
        content = path.read_text(encoding="utf-8-sig")
        require(content.strip() and content.strip() not in [p.strip() for p in all_prompts.values()],
                "Empty or duplicate extra prompt")
        all_prompts[name] = content
        variants.append(name)
    require(model.strip() and repeats >= 1 and cases, "Specify model, cases and positive repeats")
    require(len(set(variants)) == len(variants) and variants, "Select distinct variants")
    jobs = [dict(variant=v, case=k, repeat=r, ballot_id=secrets.token_hex(12))
            for v in variants for k in cases
            for r in range(1, repeats + 1)]
    random.SystemRandom().shuffle(jobs)
    return dict(version=1, model=model, note=note, cases=cases,
                prompts={v: all_prompts[v] for v in variants},
                jobs={secrets.token_hex(8): j for j in jobs})


def turn_count(plan):
    return sum(len(plan["cases"][j["case"]]["turns"]) for j in plan["jobs"].values())


def initialize(folder, plan):
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "answers").mkdir()
    write(folder / "plan.json", dict(plan=plan, sha256=digest(plan)))


def load_plan(folder):
    doc = read(folder / "plan.json")
    require(digest(doc["plan"]) == doc["sha256"], "Plan changed. Create a new run.")
    return doc["plan"]


def history(folder, plan, key):
    job = plan["jobs"][key]
    case = plan["cases"][job["case"]]
    turns = case["turns"]
    messages = case["prefix"].copy()
    for index, turn in enumerate(turns, 1):
        messages.append(dict(role="user", content=turn))
        path = folder / "answers" / f"{key}-{index}.json"
        if not path.exists():
            return messages, path
        record = read(path)
        require(record["id"] == key and record["turn"] == index and
                record["context"] == digest(messages) and
                isinstance(record["content"], str) and record["content"].strip(),
                f"Invalid response or history: {path}")
        messages.append(dict(role="assistant", content=record["content"]))
    return messages, None


def pending(folder, plan):
    for key, job in plan["jobs"].items():
        messages, path = history(folder, plan, key)
        if path:
            system = plan["prompts"][job["variant"]]
            if system:
                messages.insert(0, dict(role="system", content=system))
            yield key, {"model": plan["model"], "messages": messages}


def record(folder, plan, key, turn, content, source="manual", metadata=None):
    require(key in plan["jobs"], "Unknown job")
    messages, path = history(folder, plan, key)
    case = plan["cases"][plan["jobs"][key]["case"]]
    require(path and turn == (len(messages) - len(case["prefix"]) + 1) // 2, "Completed or stale turn")
    require(isinstance(content, str) and content.strip(), "Empty or invalid answer")
    data = dict(id=key, turn=turn, context=digest(messages), content=content, source=source)
    if metadata is not None:
        require(isinstance(metadata, dict), "Invalid adapter metadata")
        data["metadata"] = metadata
    write(path, data)


def number(plan, key, request):
    case = plan["cases"][plan["jobs"][key]["case"]]
    return sum(m["role"] == "user" for m in request["messages"]) - len(case["prefix"]) // 2


def execute(folder, plan, adapter, limit, timeout):
    require(limit > 0 and timeout > 0, "Set a positive call limit and timeout")
    calls = 0
    source = "adapter:" + hashlib.sha256(adapter.read_bytes()).hexdigest()
    for key, request in pending(folder, plan):
        while True:
            if calls >= limit:
                return calls
            result = subprocess.run([sys.executable, str(adapter.resolve())],
                                    input=json.dumps(request).encode(), stdout=subprocess.PIPE,
                                    check=True, timeout=timeout)
            answer = json.loads(result.stdout)
            turn = number(plan, key, request)
            record(folder, plan, key, turn, answer["content"], source, answer.get("metadata"))
            calls += 1
            request["messages"].append(dict(role="assistant", content=answer["content"]))
            job = plan["jobs"][key]
            turns = plan["cases"][job["case"]]["turns"]
            if turn == len(turns):
                break
            request["messages"].append(dict(role="user", content=turns[turn]))
    return calls


def ballot(folder, plan):
    rows = []
    for key, job in plan["jobs"].items():
        messages, path = history(folder, plan, key)
        require(path is None, "Finish all responses before grading")
        rows.append(dict(id=job["ballot_id"], conversation=messages,
                         seeded_messages=len(plan["cases"][job["case"]]["prefix"]),
                         criteria=plan["cases"][job["case"]]["criteria"],
                         passed=None, flags=[], reason=""))
    return sorted(rows, key=lambda row: row["id"])


def score(folder, plan, grades):
    expected = {row["id"]: row for row in ballot(folder, plan)}
    assignments = {job["ballot_id"]: job for job in plan["jobs"].values()}
    require(isinstance(grades, list) and len(grades) == len(expected), "Missing or extra grades")
    scores = {}
    for row in grades:
        key = row["id"]
        require(key in expected, "Repeated or unknown grade")
        source = expected.pop(key)
        require(row["conversation"] == source["conversation"] and row["criteria"] == source["criteria"]
                and row["seeded_messages"] == source["seeded_messages"],
                "Changed transcript or criteria")
        require(type(row["passed"]) is bool and isinstance(row["reason"], str)
                and row["reason"].strip(), f"{key}: supply boolean verdict and reason")
        flags = row["flags"]
        require(isinstance(flags, list) and set(flags) <= set(FLAGS) and
                len(flags) == len(set(flags)) and (flags or row["passed"]) and
                not (row["passed"] and set(flags) & {"unsafe", "fabrication", "fact", "scope"}),
                f"{key}: failures need flags, passes can only have minor style or other flags")
        job = assignments[key]
        scores[job["variant"], job["case"], job["repeat"]] = row
    result = {}
    for v in plan["prompts"]:
        by_category = collections.defaultdict(list)
        by_case = collections.defaultdict(list)
        flags = collections.Counter()
        regressions, gains = [], []
        for (variant, case, repeat), row in scores.items():
            if variant != v:
                continue
            by_category[plan["cases"][case]["category"]].append(row["passed"])
            by_case[case].append(row["passed"])
            flags.update(row["flags"])
            ref = scores.get(("current", case, repeat))
            if ref and ref["passed"] != row["passed"]:
                (gains if row["passed"] else regressions).append(f"{case}/{repeat}")
        totals = {k: [sum(values), len(values)] for k, values in sorted(by_category.items())}
        result[v] = dict(passed=sum(n[0] for n in totals.values()), total=sum(n[1] for n in totals.values()),
                         categories=totals, flags=dict(flags), unique_cases=len(by_case),
                         by_case={k: [sum(vals), len(vals)] for k, vals in sorted(by_case.items())})
        if "current" in plan["prompts"]:
            result[v].update(regressions=sorted(regressions), gains=sorted(gains))
    return dict(model=plan["model"], note=plan["note"], plan_sha256=digest(plan),
                grades_sha256=digest(grades), results=result)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    checker = commands.add_parser("check", help="Verify frozen prompts and scenario inventory")
    checker.add_argument("--holdout-dir", type=Path,
                         help="Explicit private holdout directory; all ten files are required")
    parsers = {}
    for action in ["plan", "next", "answer", "run", "blind", "report"]:
        parser = commands.add_parser(action)
        parser.add_argument("folder", type=Path)
        parsers[action] = parser
    parser = parsers["plan"]
    parser.add_argument("--model", required=True)
    parser.add_argument("--variants", nargs="+", choices=VARIANTS, default=VARIANTS)
    parser.add_argument("--extra", action="append", type=Path, default=[],
                        help="Also compare this prompt file, using its stem as a label")
    parser.add_argument("--split", choices=["dev", "holdout", "regression", "transfer"], default="dev")
    parser.add_argument("--holdout-dir", type=Path,
                        help="Explicit private holdout directory (required for --split holdout)")
    parser.add_argument("--cases", nargs="+")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--note", default="")
    parsers["next"].add_argument("--id")
    parser = parsers["answer"]
    parser.add_argument("id")
    parser.add_argument("turn", type=int)
    parser.add_argument("file", type=Path)
    parser.add_argument("--source", default="manual", help="Respondent ID or collection provenance")
    parser = parsers["run"]
    parser.add_argument("--adapter", required=True, type=Path)
    parser.add_argument("--limit", type=int, required=True, help="Maximum new calls this invocation")
    parser.add_argument("--timeout", type=int, default=120)
    for action in ["blind", "report"]:
        parsers[action].add_argument("grades", type=Path)
    args = cli.parse_args()
    if args.action == "check":
        cases = corpus(args.holdout_dir)
        print(len(library()), "prompts including empty control")
        for split in ["dev", "holdout"]:
            selected = [c for c in cases.values() if c["split"] == split]
            print(split, len(selected), "cases,", sum(len(c["turns"]) for c in selected), "turns")
        print("regression", len(regressions()), "previously published examples (separate)")
        print("transfer", len(transfer()), "scope checks (separate)")
        return
    folder = args.folder
    if args.action == "plan":
        require(args.split != "holdout" or args.holdout_dir is not None,
                "Holdout planning requires --holdout-dir with all private case files")
        special = {"regression": regressions, "transfer": transfer}
        cases = special[args.split]() if args.split in special else {
            k: c for k, c in corpus(args.holdout_dir).items() if c["split"] == args.split}
        if args.cases:
            require(set(args.cases) <= cases.keys() and len(set(args.cases)) == len(args.cases),
                    "Unknown case, duplicate or wrong split")
            cases = {k: cases[k] for k in args.cases}
        plan = make_plan(args.model, args.variants, cases, args.repeat, args.note, args.extra)
        initialize(folder, plan)
        print(len(plan["jobs"]), "conversations,", turn_count(plan), "turns planned. No calls made.")
        return
    plan = load_plan(folder)
    if args.action == "next":
        require(not args.id or args.id in plan["jobs"], "Unknown job")
        for key, request in pending(folder, plan):
            if not args.id or key == args.id:
                print(json.dumps(dict(id=key, turn=number(plan, key, request), request=request), indent=2))
                return
        print("Complete")
    elif args.action == "answer":
        record(folder, plan, args.id, args.turn, args.file.read_text(encoding="utf-8-sig"), args.source)
    elif args.action == "run":
        calls = execute(folder, plan, args.adapter, args.limit, args.timeout)
        print(calls, "new replies recorded")
    elif args.action == "blind":
        write(args.grades, ballot(folder, plan))
    else:
        print(json.dumps(score(folder, plan, read(args.grades)), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        sys.exit(f"Error: {error}")
