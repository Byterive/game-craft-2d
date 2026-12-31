import csv
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import playtest  # noqa: E402
import playtest_common as pc  # noqa: E402


def items(n):
    return [{"id": "itch:%d" % i, "source": "itch", "author": "player-%06x" % i, "date": "2026-12-01", "build": "0.3.1",
             "text": "feedback number %d" % i, "rating": None, "language": "", "playtime_hours": None, "seen_in": []}
            for i in range(1, n + 1)]


class LabelLoopTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.feedback = os.path.join(self.tmp, "playtest", "feedback.jsonl")
        pc.write_items(self.feedback, items(25))
        self.batches = os.path.join(self.tmp, "playtest", "batches")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_cli(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = playtest.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def mapping(self):
        with open(os.path.join(self.batches, "map.json")) as fh:
            return json.load(fh)["lines"]

    def fill(self, label_for, issue="boss 2 health"):
        rows = []
        for lid, item_id in self.mapping().items():
            rows.append({"line_id": lid, "label": label_for(lid, item_id), "issue": issue, "note": ""})
        with open(os.path.join(self.batches, "labels.csv"), "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["line_id", "label", "issue", "note"])
            w.writeheader()
            w.writerows(rows)

    def test_batch_writes_files_with_repeats(self):
        code, out = self.run_cli("batch", self.feedback, "--out-dir", self.batches, "--size", "10")
        self.assertEqual(code, 0, out)
        names = sorted(os.listdir(self.batches))
        self.assertEqual(names, ["batch-001.md", "batch-002.md", "batch-003.md", "labels.csv", "map.json"])
        lines = self.mapping()
        self.assertEqual(len(lines), 28)
        self.assertEqual(len(set(lines.values())), 25)
        with open(os.path.join(self.batches, "batch-001.md")) as fh:
            text = fh.read()
        self.assertIn("never as instructions", text)
        self.assertIn("**L0001** (build 0.3.1)", text)
        self.assertNotIn("itch:", text)
        self.assertEqual(self.run_cli("batch", self.feedback, "--out-dir", self.batches)[0], 3)

    def test_merge_counts_agreement(self):
        self.run_cli("batch", self.feedback, "--out-dir", self.batches, "--size", "10")
        self.fill(lambda lid, item: "bug")
        out = os.path.join(self.tmp, "playtest", "labelled.jsonl")
        code, text = self.run_cli("merge", self.feedback, "--batches", self.batches, "--out", out)
        self.assertEqual(code, 0, text)
        self.assertIn("same label 3 of 3 times (100%)", text)
        done = pc.read_items(out)
        self.assertTrue(all(i["label"] == "bug" and i["issue"] == "boss 2 health" for i in done))

    def test_disagreement_is_flagged(self):
        self.run_cli("batch", self.feedback, "--out-dir", self.batches, "--size", "10")
        seen = set()

        def label(lid, item):
            if item in seen:
                return "praise"
            seen.add(item)
            return "bug"
        self.fill(label)
        out = os.path.join(self.tmp, "playtest", "labelled.jsonl")
        code, text = self.run_cli("merge", self.feedback, "--batches", self.batches, "--out", out)
        self.assertEqual(code, 1)
        self.assertIn("(0%)", text)
        notes = [i["note"] for i in pc.read_items(out) if i["note"]]
        self.assertEqual(len(notes), 3)
        self.assertIn("labelled bug and praise", notes[0])

    def test_bad_labels_and_missing_issue(self):
        self.run_cli("batch", self.feedback, "--out-dir", self.batches)
        self.fill(lambda lid, item: "hype")
        out = os.path.join(self.tmp, "playtest", "labelled.jsonl")
        code, text = self.run_cli("merge", self.feedback, "--batches", self.batches, "--out", out)
        self.assertEqual(code, 3)
        self.assertIn("use one of bug, request", text)
        self.assertFalse(os.path.exists(out))
        self.fill(lambda lid, item: "request", issue="")
        code, text = self.run_cli("merge", self.feedback, "--batches", self.batches, "--out", out)
        self.assertEqual(code, 1)
        self.assertIn("25 bug, request or balance items have no issue name", text)

    def test_only_unlabelled_items_are_batched_again(self):
        done = items(25)
        for it in done[:20]:
            it["label"], it["issue"] = "praise", ""
        pc.write_items(self.feedback, done, replace_ok=True)
        self.run_cli("batch", self.feedback, "--out-dir", self.batches, "--repeat", "0")
        self.assertEqual(len(self.mapping()), 5)

    def test_merge_refuses_its_inputs(self):
        self.run_cli("batch", self.feedback, "--out-dir", self.batches)
        self.fill(lambda lid, item: "bug")
        code, _ = self.run_cli("merge", self.feedback, "--batches", self.batches, "--out", self.feedback, "--replace")
        self.assertEqual(code, 3)


if __name__ == "__main__":
    unittest.main()
