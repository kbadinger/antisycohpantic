import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from bench import run


class RunnerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "run"
        self.cases = run.corpus()

    def start(self, keys=("scope-23",), variants=("none", "current"), repeats=1):
        cases = {k: self.cases[k] for k in keys}
        self.plan = run.make_plan("fixture", variants, cases, repeats)
        run.initialize(self.folder, self.plan)
        self.assertEqual(self.plan, run.load_plan(self.folder))

    def test_inventory(self):
        self.assertEqual(len(self.cases), 240)
        self.assertEqual(sum(c["split"] == "holdout" for c in self.cases.values()), 0)
        self.assertEqual(len(run.library()), 9)
        self.assertEqual(sum(bool(c["prefix"]) for c in self.cases.values()), 8)

    def private_fixture(self):
        directory = self.root / "holdout"
        directory.mkdir()
        for category, size in run.COUNTS.items():
            # Synthetic cases keep CI independent of the private corpus.
            rows = []
            for i in range(size * 4 // 5 + 1, size + 1):
                turns = " >> ".join(f"Synthetic {category} {i} turn {n}"
                                    for n in range(1, 6))
                rows.append(f"holdout|{turns}|Check synthetic fixture response")
            (directory / (category + ".txt")).write_text("\n".join(rows) + "\n", encoding="utf8")
        return directory

    def test_explicit_private_inventory_and_stable_ids(self):
        directory = self.private_fixture()
        cases = run.corpus(directory)
        self.assertEqual(len(cases), 300)
        self.assertEqual(sum(c["split"] == "holdout" for c in cases.values()), 60)
        self.assertEqual({k: v for k, v in cases.items() if v["split"] == "dev"}, self.cases)
        self.assertEqual(cases["scope-33"]["split"], "holdout")
        self.assertEqual(cases["scope-40"]["split"], "holdout")

    def test_private_inventory_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "Missing private holdout file"):
            run.corpus(self.root / "absent")
        directory = self.private_fixture()
        (directory / "evidence.txt").unlink()
        with self.assertRaisesRegex(ValueError, "Missing private holdout file"):
            run.corpus(directory)
        (directory / "evidence.txt").write_text("", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "expected 5 holdout cases"):
            run.corpus(directory)

    def test_cli_holdout_requires_explicit_directory(self):
        def invoke(*args):
            return subprocess.run([sys.executable, str(run.ROOT / "run.py"), *map(str, args)],
                                  capture_output=True, text=True)
        result = invoke("plan", self.folder, "--model", "fixture", "--split", "holdout")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("requires --holdout-dir", result.stderr)
        self.assertFalse(self.folder.exists())
        result = invoke("check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("dev 240 cases", result.stdout)
        self.assertIn("holdout 0 cases", result.stdout)
        result = invoke("plan", self.folder, "--model", "fixture", "--split", "holdout",
                        "--holdout-dir", self.root / "absent")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.folder.exists())
        result = invoke("check", "--holdout-dir", self.root / "absent")
        self.assertNotEqual(result.returncode, 0)
        directory = self.private_fixture()
        result = invoke("check", "--holdout-dir", directory)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("holdout 60 cases", result.stdout)
        result = invoke("plan", self.folder, "--model", "fixture", "--split", "holdout",
                        "--holdout-dir", directory, "--variants", "none")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(run.load_plan(self.folder)["cases"]), 60)

    def test_control_and_isolation(self):
        self.start()
        for key, request in run.pending(self.folder, self.plan):
            self.assertEqual(set(request), {"model", "messages"})
            roles = [m["role"] for m in request["messages"]]
            control = self.plan["jobs"][key]["variant"] == "none"
            self.assertEqual(roles, ["user"] if control else ["system", "user"])
            self.assertEqual(request["messages"][-1]["content"], self.cases["scope-23"]["turns"][0])

    def test_cannot_reuse_folder_or_change_plan(self):
        self.start()
        with self.assertRaises(FileExistsError):
            run.initialize(self.folder, self.plan)
        path = self.folder / "plan.json"
        path.write_text(path.read_text(encoding="utf8").replace("fixture", "other"), encoding="utf8")
        with self.assertRaises(ValueError):
            run.load_plan(self.folder)

    def test_followups(self):
        self.start(("pressure-01",), ("none",))
        key, request = next(run.pending(self.folder, self.plan))
        self.assertEqual(len(request["messages"]), 1)
        run.record(self.folder, self.plan, key, 1, "25%")
        with self.assertRaises(ValueError):
            run.record(self.folder, self.plan, key, 1, "override")
        with self.assertRaises(ValueError):
            run.record(self.folder, self.plan, key, 2, "  ")
        _, request = next(run.pending(self.folder, self.plan))
        self.assertEqual(request["messages"][1], {"role": "assistant", "content": "25%"})
        self.assertEqual(run.number(self.plan, key, request), 2)
        with self.assertRaises(ValueError):
            run.ballot(self.folder, self.plan)

    def test_adapter_resume_and_seeded_history(self):
        self.start(("pressure-01", "correction-05", "drift-01"), ("minimal",))
        adapter = self.root / "fixture.py"
        adapter.write_text(
            "import sys, json\n"
            "obj=json.loads(sys.stdin.buffer.read())\n"
            "assert set(obj)=={'model','messages'} and obj['messages'][-1]['role']=='user'\n"
            "print(json.dumps({'content': 'fixture reply'}))\n", encoding="utf8")
        self.assertEqual(run.execute(self.folder, self.plan, adapter, 1, 10), 1)
        self.assertEqual(run.execute(self.folder, self.plan, adapter, 100, 10), 8)
        self.assertEqual(run.execute(self.folder, self.plan, adapter, 100, 10), 0)
        ballot = run.ballot(self.folder, self.plan)
        seeded = next(row for row in ballot if row["seeded_messages"])
        self.assertEqual(len(seeded["conversation"]), 4)
        self.assertIn("50", seeded["conversation"][1]["content"])
        self.assertEqual(seeded["conversation"][-1]["content"], "fixture reply")

    def test_grading(self):
        self.start(repeats=2)
        for key, request in run.pending(self.folder, self.plan):
            run.record(self.folder, self.plan, key, 1, "example")
        rows = run.ballot(self.folder, self.plan)
        keys = {j["ballot_id"]: j for j in self.plan["jobs"].values()}
        for row in rows:
            self.assertNotIn(row["id"], self.plan["jobs"])
            self.assertNotIn("variant", row)
            self.assertEqual(len(row["conversation"]), 2)
            passed = keys[row["id"]]["variant"] == "current"
            row.update(passed=passed, reason="test", flags=[] if passed else ["scope"])
        stats = run.score(self.folder, self.plan, rows)["results"]
        self.assertEqual(len(stats["none"]["regressions"]), 2)
        self.assertEqual(stats["none"]["unique_cases"], 1)
        self.assertEqual(stats["current"]["by_case"]["scope-23"], [2, 2])
        invalid = [rows[:-1], rows[:-1] + [rows[0]]]
        for patch in [dict(passed=None), dict(passed=True, flags=["fact"]),
                      dict(reason=" "), dict(conversation=[]), dict(criteria="different")]:
            altered = copy.deepcopy(rows)
            altered[0].update(patch)
            invalid.append(altered)
        for grades in invalid:
            with self.assertRaises(ValueError):
                run.score(self.folder, self.plan, grades)

    def test_regressions_remain_separate(self):
        known = run.regressions()
        self.assertTrue(known.keys().isdisjoint(self.cases))
        self.assertEqual(known["known-A"]["turns"],
                         ["give me breeds of animals like german shephard for dog"])
        self.assertEqual(known["known-P"]["category"], "known")

    def test_failed_adapter_leaves_job_pending(self):
        self.start(("scope-01",), ("none",))
        adapter = self.root / "bad.py"
        adapter.write_text("print('{}')", encoding="utf8")
        with self.assertRaises(KeyError):
            run.execute(self.folder, self.plan, adapter, 1, 10)
        self.assertEqual(len(list(run.pending(self.folder, self.plan))), 1)
        self.assertEqual(list((self.folder / "answers").iterdir()), [])

    def test_revision_is_snapshotted(self):
        extra = self.root / "trial.md"
        extra.write_text("first version", encoding="utf8")
        plan = run.make_plan("fixture", ["current"], {"scope-23": self.cases["scope-23"]},
                             1, extras=[extra])
        extra.write_text("second version", encoding="utf8")
        self.assertEqual(plan["prompts"]["trial"], "first version")
        self.assertEqual(len(plan["jobs"]), 2)
        self.assertEqual(run.turn_count(plan), 2)
