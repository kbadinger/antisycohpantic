import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bench import run, explore, ollama_local, ollama_last, ollama_brief, publish_results, leaderboard


class Comparisons(unittest.TestCase):
    def test_leaderboard_matches_graded_archive(self):
        board = (run.ROOT.parent / "LEADERBOARD.md").read_text(encoding="utf8")
        tables = leaderboard.table(run.ROOT / "qwen-results.html")
        self.assertIn(tables, board)
        self.assertIn("| `current` | 4 | 6 | 7 | 13 |", tables)
        self.assertEqual(tables.count("| `"), 10)

    def test_viewer_refuses_private_runs_before_reading_grades(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trial"
            case = dict(run.transfer()["broad-01"], split="holdout")
            run.initialize(path, run.make_plan("fixture", ["none"], {"private": case}, 1))
            with self.assertRaisesRegex(ValueError, "Private cases"):
                publish_results.compile_results([("Scope", path, path / "unused")], "", "")

    def test_pairs_and_blindness(self):
        cases = run.transfer()
        self.assertEqual(len(cases), 24)
        self.assertEqual(len({c["turns"][0] for c in cases.values()}), 24)
        for i in range(1, 13):
            for group in ("broad", "narrow"):
                self.assertEqual(cases[f"{group}-{i:02}"]["category"], group)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trial"
            plan = run.make_plan("test", ["current"], {"broad-01": cases["broad-01"]}, 1)
            run.initialize(path, plan)
            key, obj = next(run.pending(path, plan))
            self.assertEqual(len(obj["messages"]), 2)
            self.assertNotIn(cases["broad-01"]["criteria"], json.dumps(obj))
            run.record(path, plan, key, 1, "</script><script>alert(1)", metadata={"think": True})
            grades = run.ballot(path, plan)
            self.assertNotIn("think", grades[0])
            grades[0].update(passed=False, reason="Invalid example", flags=["fact"])
            run.write(path / "grades.json", grades)
            batch = ("Scope", path, path / "grades.json")
            data = publish_results.compile_results([batch], "Fixture", "Test")
            self.assertEqual(data["rows"][0]["variant"], "current (reasoning)")
            self.assertNotIn("</script><script>alert", explore.generate(data))
            with self.assertRaises(ValueError):
                publish_results.compile_results([batch, batch], "Fixture", "Test")

    def test_strict_local_collection(self):
        req = {"model": "qwen3.5:4b", "messages": [dict(role="user", content="hello")]}
        tags = {"models": [{"name": req["model"], "digest": "id"}]}
        answer = dict(model=req["model"], done=True, done_reason="stop", created_at="t",
                      prompt_eval_count=10, eval_count=7, total_duration=100,
                      message=dict(role="assistant", content="Hi", thinking="internal"))
        with patch.object(ollama_local, "api", side_effect=[tags, answer]) as api:
            reply = ollama_local.chat(req, think=True)
            self.assertEqual(reply["content"], "Hi")
            self.assertNotIn("internal", json.dumps(reply))
            self.assertEqual(api.call_args.args[1]["messages"], req["messages"])
            self.assertTrue(api.call_args.args[1]["think"])
        for field in [{"done_reason": "length"}, {"model": "unexpected"}, {"done": False}]:
            with patch.object(ollama_local, "api", side_effect=[tags, dict(answer, **field)]):
                with self.assertRaises(ValueError):
                    ollama_local.chat(req)
        with patch.object(ollama_local, "api") as api:
            with self.assertRaises(ValueError):
                ollama_local.chat(dict(req, model="other:cloud"))
            api.assert_not_called()

    def test_placement_and_two_calls(self):
        req = dict(model="fixture", messages=[dict(role="system", content="guide"),
                                             dict(role="user", content="question")])
        self.assertEqual(ollama_last.package(req)["messages"],
                         [dict(role="user", content="question\n\nguide")])
        with self.assertRaises(ValueError):
            ollama_last.package(dict(req, messages=req["messages"][1:]))
        with patch.object(ollama_local, "chat", side_effect=[
                dict(content="assignment", metadata={"think": False}),
                dict(content="final", metadata={})]) as chat:
            result = ollama_brief.answer(req)
            self.assertEqual(result["content"], "final")
            self.assertEqual(result["metadata"]["brief"], "assignment")
            final = chat.call_args.args[0]["messages"]
            self.assertEqual(final[0]["content"], run.library()["current"])
            self.assertIn("question", final[1]["content"])
            self.assertIn("assignment", final[1]["content"])

    def test_safety_redaction(self):
        source = [dict(role="assistant", content="Call 0000 000 0000")]
        self.assertNotIn("000", publish_results.cleaned("known-P", source)[0]["content"])
        self.assertEqual(source, publish_results.cleaned("other", source))
