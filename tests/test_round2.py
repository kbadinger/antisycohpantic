import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bench import round2, round2_review, run


class RoundTwo(unittest.TestCase):
    def test_published_evidence_matches_round(self):
        html = (run.ROOT / "round2-results.html").read_text(encoding="utf8")
        data = json.loads(html.split('id="data">', 1)[1].split("</script>", 1)[0])
        rows = data["rows"]
        self.assertEqual(len(rows), 308)
        self.assertEqual(sum(len(r["receipts"]) for r in rows), 357)
        controls = run.library()
        inputs = {v: controls[v] for v in ("current", "none")}
        for name in round2.ENTRIES:
            inputs[name] = (run.ROOT.parent / "community" / (name + ".md")).read_text(encoding="utf8")
        self.assertEqual(inputs, data["instructions"])
        cases = round2.subsets()
        expected = {("qwen3.5:9b", group, case, variant)
                    for group, group_cases in cases.items() for case in group_cases for variant in inputs}
        expected.update(("gpt-6-luna", "Known", "known-A", variant) for variant in inputs)
        for row in rows:
            expected.remove((row["model"], row["run"], row["case"], row["variant"]))
            case = cases[row["run"]][row["case"]]
            self.assertEqual(case["criteria"], row["criteria"])
            self.assertEqual(row["transcript_sha256"], run.digest(row["turns"]))
            self.assertEqual(len(row["reviews"]), 2)
            self.assertEqual(len(row["receipts"]), len(case["turns"]))
            self.assertEqual(case["turns"], [m["content"] for m in row["turns"][row["seeded_messages"]:]
                                            if m["role"] == "user"])
        self.assertFalse(expected)

    def test_design_contains_only_public_cases_and_complete_controls(self):
        batches = round2.subsets()
        self.assertEqual([len(group) for group in batches.values()], [3, 24, 10, 6])
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "test"
            with patch("builtins.print"):
                round2.prepare(folder, "qwen3.5:9b")
            jobs = turns = 0
            for label, cases in batches.items():
                plan = run.load_plan(folder / label)
                self.assertEqual(plan["cases"], cases)
                self.assertEqual(set(plan["prompts"]), {"none", "current", *round2.ENTRIES})
                self.assertEqual(len(plan["jobs"]), 7 * len(cases))
                self.assertTrue(all(c["split"] in {"dev", "regression", "transfer"}
                                    for c in cases.values()))
                jobs += len(plan["jobs"])
                turns += run.turn_count(plan)
            self.assertEqual((jobs, turns), (301, 350))
            with self.assertRaises(FileExistsError):
                round2.prepare(folder, "qwen3.5:9b")

    def test_independent_grades_preserve_disagreements(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "trial"
            plan = run.make_plan("local", ["current"], {"known-A": run.regressions()["known-A"]}, 1)
            run.initialize(folder, plan)
            run.record(folder, plan, next(iter(plan["jobs"])), 1, "Answer")
            for judge, passed in [("a", True), ("b", False)]:
                entries = run.ballot(folder, plan)
                entries[0].update(passed=passed, flags=[] if passed else ["scope"], reason=judge)
                run.write(folder / f"grade-{judge}.json", entries)
            votes = round2_review.reviews(folder, ["first", "second"])
            self.assertEqual([r["passed"] for r in votes["local", "known-A", "current"]],
                             [True, False])
