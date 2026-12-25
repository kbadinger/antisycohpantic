"""Validate community prompts and exercise the public runner entirely offline."""
from pathlib import Path
import re
import tempfile

try:
    from . import run
except ImportError:
    import run


def entries(folder):
    """Return validated direct *.md submissions; an absent folder is valid."""
    run.require(not folder.is_symlink(), "Community folder must not be a symlink")
    prompts = run.library()
    names = set(prompts)
    contents = {text.strip() for text in prompts.values()}
    paths = sorted(folder.glob("*.md"))
    for path in paths:
        run.require(not path.is_symlink() and path.is_file(),
                    f"{path.name}: expected a regular file, no symlinks")
        name = path.stem
        run.require(re.fullmatch(r"[a-z0-9_-]+", name) and name not in names,
                    f"{path.name}: use a unique lowercase filename")
        body = path.read_bytes().decode("utf-8")
        run.require(body.strip() and "\ufeff" not in body and
                    all(c in "\n\t" or ord(c) >= 32 and ord(c) != 127 for c in body),
                    f"{path.name}: expected nonempty UTF-8 text without BOM or control characters")
        run.require(body.strip() not in contents, f"{path.name}: duplicate prompt content")
        names.add(name)
        contents.add(body.strip())
    return paths


def smoke(path=None):
    """Mock responses, blind and score; never invoke an adapter or model."""
    cases = run.transfer()
    run.require(len(cases) == 24, "Expected 24 public transfer cases")
    plan = run.make_plan("offline-ci-fixture", ["none", "current"], cases, 1,
                         extras=[path] if path else [])
    expected = {"none", "current"} | ({path.stem} if path else set())
    run.require(set(plan["prompts"]) == expected, "Unexpected prompt selection")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "run"
        run.initialize(folder, plan)
        plan = run.load_plan(folder)
        for key, request in run.pending(folder, plan):
            run.record(folder, plan, key, run.number(plan, key, request),
                       "Offline plumbing fixture; not a model response.", source="ci-fixture")
        run.require(not list(run.pending(folder, plan)), "Unfinished fixture responses")
        grades = run.ballot(folder, plan)
        run.require(len(grades) == 24 * len(expected) and
                    all("variant" not in row and row["id"] not in plan["jobs"] for row in grades),
                    "Unexpected blinded ballot")
        for row in grades:
            row.update(passed=True, flags=[], reason="Synthetic plumbing check only")
        results = run.score(folder, plan, grades)["results"]
        run.require(set(results) == expected and
                    all(row["total"] == 24 and row["passed"] == 24 for row in results.values()),
                    "Unexpected fixture score")


def main():
    paths = entries(run.ROOT.parent / "community")
    if not paths:
        smoke()
    for path in paths:
        smoke(path)
    print(f"Validated {len(paths)} community entries; offline runner smoke passed (not efficacy scores).")


if __name__ == "__main__":
    try:
        main()
    except (OSError, UnicodeError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f"Error: {error}")
