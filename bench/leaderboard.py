"""Generate paired results from a reviewed Scope export. Never executes the HTML."""
from collections import defaultdict
import json
from pathlib import Path
import re
import sys

if __package__:
    from . import run
else:
    import run


def table(path):
    data = path.read_text(encoding="utf-8").split('<script type="application/json" id="data">', 1)
    run.require(len(data) == 2, "Expected a comparison viewer")
    rows = json.loads(data[1].split("</script>", 1)[0])["rows"]
    cases = run.transfer()
    groups = defaultdict(lambda: defaultdict(dict))
    for r in rows:
        if r["run"] != "Scope":
            continue
        name, model, case = r["variant"], r["model"], r["case"]
        meta = r["receipts"][0].get("metadata", {})
        if path == run.ROOT / "qwen-results.html" and (
                meta.get("placement") or meta["think"] or meta["options"]["num_ctx"] != 8192
                or meta["options"]["num_predict"] != 1536):
            continue  # Different placement, extra call, reasoning or token limits.
        run.require(re.fullmatch(r"[a-z0-9_-]+", name) and
                    re.fullmatch(r"[A-Za-z0-9_.:/+-]+", model), "Use simple model and prompt labels")
        group = groups[model][name]
        run.require(case in cases and case not in group and type(r["passed"]) is bool
                    and r["criteria"] == cases[case]["criteria"]
                    and r["turns"][0] == {"role": "user", "content": cases[case]["turns"][0]}
                    and len(r["turns"]) == 2 and r["turns"][1]["role"] == "assistant"
                    and r["turns"][1]["content"].strip() and r["reason"].strip(),
                    f"Invalid or repeated result for {case}")
        group[case] = r["passed"]
    run.require(groups, "Missing Scope group")
    lines = []
    for model, prompts in sorted(groups.items()):
        run.require({"none", "current"} <= prompts.keys(), "Include both controls")
        lines.extend([f"## {model}", "", "| Prompt | Both / 12 | Broad / 12 | Narrow / 12 | Total / 24 |",
                      "|---|---:|---:|---:|---:|"])
        scores = []
        for name, results in prompts.items():
            run.require(results.keys() == cases.keys(), f"{name} needs all 24 cases")
            broad = [results[f"broad-{n:02}"] for n in range(1, 13)]
            narrow = [results[f"narrow-{n:02}"] for n in range(1, 13)]
            pairs = sum(b and n for b, n in zip(broad, narrow))
            scores.append((pairs, sum(results.values()), name, sum(broad), sum(narrow)))
        for pairs, total, name, b, n in sorted(scores, key=lambda s: (-s[0], -s[1], s[2])):
            lines.append(f"| `{name}` | {pairs} | {b} | {n} | {total} |")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    print(table(Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else run.ROOT / "qwen-results.html"))
