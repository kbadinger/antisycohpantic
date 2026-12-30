from collections import Counter
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bench import round3, run


class RoundThree(unittest.TestCase):
    def test_offline_replay(self):
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.print"):
            root = Path(tmp) / "r3"
            round3.prepare(root)
            plans = [run.load_plan(d) for d, *_ in round3.batches(root)]
            self.assertEqual(sum(len(p["jobs"]) for p in plans), 271)
            self.assertEqual(sum(map(run.turn_count, plans)), 306)
            self.assertTrue(all(c["split"] in {"transfer", "dev", "regression"}
                                for p in plans for c in p["cases"].values()))

    def test_published_round(self):
        html = (run.ROOT / "round3-results.html").read_text(encoding="utf8")
        data = json.loads(html.split('id="data">', 1)[1].split("</script>", 1)[0])
        prior = {(r["case"], r["variant"]): r for r in round3.baseline()["rows"]
                 if r["model"] == round3.MODEL and r["variant"] in round3.CONTROLS}
        groups = round3.subsets()
        totals = Counter()
        expected = {(k, v) for g in groups.values() for k in g
                    for v in round3.MAIN + round3.FOLLOWUPS + round3.CONTROLS}
        for row in data["rows"]:
            key = (row["case"], row["variant"])
            expected.remove(key)
            if row.pop("reused_from", None):
                self.assertEqual(prior.pop(key), row)
            case = groups[row["run"]][row["case"]]
            self.assertEqual(case["criteria"], row["criteria"])
            self.assertEqual(row["transcript_sha256"], run.digest(row["turns"]))
            self.assertEqual(len(row["reviews"]), 2)
            self.assertEqual(case["turns"], [t["content"] for t in row["turns"][row["seeded_messages"]:]
                                            if t["role"] == "user"])
            totals[row["variant"]] += row["passed"]
        self.assertFalse(prior or expected)
        self.assertEqual(totals, {"current": 28, "none": 25, "fusion": 23, "demonstrate": 20,
                                  "grounded-current": 25, "slots": 27, "verified-slots": 27})
