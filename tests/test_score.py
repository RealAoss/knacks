import json
import tempfile
import unittest
from pathlib import Path

from _util import load, run_main, snapshot

score = load("blind-eval", "score.py")

# Hand-worked example. Positive when score >= threshold.
#   item gold score
#   a    1    0.9
#   b    0    0.8
#   c    1    0.7
#   d    1    0.4
#   e    0    0.3
#   f    0    0.1
# At 0.5: predicted positive = a, b, c -> TP 2 (a, c), FP 1 (b), FN 1 (d), TN 2.
#   precision 2/3, recall 2/3, F1 2/3.
# F1 by candidate threshold: 0.1 -> 6/9, 0.3 -> 0.75, 0.4 -> 6/7, 0.7 -> 2/3,
#   0.8 -> 0.4 (TP 1, FP 1, FN 2), 0.9 -> 0.5 (TP 1, FP 0, FN 2). Best is 0.4 with P 0.75, R 1.
CSV = "item,gold,score\na,1,0.9\nb,0,0.8\nc,1,0.7\nd,1,0.4\ne,0,0.3\nf,0,0.1\n"


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.csv = self.dir / "results.csv"
        self.csv.write_text(CSV, encoding="utf-8")

    def test_counts_and_metrics_at_threshold(self):
        rows = score.load_rows(self.csv)
        c = score.confusion(rows, 0.5)
        self.assertEqual((c.tp, c.fp, c.fn, c.tn), (2, 1, 1, 2))
        self.assertAlmostEqual(c.precision, 2 / 3)
        self.assertAlmostEqual(c.recall, 2 / 3)
        self.assertAlmostEqual(c.f1, 2 / 3)

    def test_best_threshold(self):
        thr, c = score.best_threshold(score.load_rows(self.csv))
        self.assertEqual(thr, 0.4)
        self.assertEqual((c.tp, c.fp, c.fn, c.tn), (3, 1, 0, 2))
        self.assertAlmostEqual(c.precision, 0.75)
        self.assertAlmostEqual(c.recall, 1.0)
        self.assertAlmostEqual(c.f1, 6 / 7)

    def test_errors_are_listed(self):
        fps, fns = score.errors(score.load_rows(self.csv), 0.5)
        self.assertEqual([r.label for r in fps], ["b"])
        self.assertEqual([r.label for r in fns], ["d"])

    def test_cli_text_report(self):
        before = snapshot(self.dir)
        code, out, _ = run_main(score, [self.csv, "--threshold", "0.5"])
        self.assertEqual(code, 0)
        self.assertIn("TP 2  FP 1  FN 1  TN 2", out)
        self.assertIn("precision 0.667  recall 0.667  F1 0.667", out)
        self.assertIn("Best-F1 threshold on this file: 0.4", out)
        self.assertIn("precision 0.750  recall 1.000  F1 0.857", out)
        self.assertIn("False positives (1):", out)
        self.assertIn("False negatives (1):", out)
        self.assertEqual(before, snapshot(self.dir), "score.py must not write files")

    def test_cli_json(self):
        code, out, _ = run_main(score, [self.csv, "-t", "0.5", "--json"])
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(data["at_threshold"]["tp"], 2)
        self.assertEqual(data["best_f1_threshold"]["threshold"], 0.4)
        self.assertEqual([e["label"] for e in data["false_negatives"]], ["d"])

    def test_jsonl_pairs_and_word_labels(self):
        path = self.dir / "pairs.jsonl"
        lines = [{"a": "x", "b": "y", "gold": "same", "score": 0.9},
                 {"a": "x", "b": "z", "gold": "different", "score": 0.7},
                 {"a": "p", "b": "q", "gold": True, "score": 0.2}]
        path.write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")
        rows = score.load_rows(path)
        self.assertEqual(rows[0].label, "x | y")
        c = score.confusion(rows, 0.5)
        self.assertEqual((c.tp, c.fp, c.fn, c.tn), (1, 1, 1, 0))

    def test_undefined_metrics_are_not_invented(self):
        path = self.dir / "neg.csv"
        path.write_text("item,gold,score\na,0,0.1\nb,0,0.2\n", encoding="utf-8")
        rows = score.load_rows(path)
        c = score.confusion(rows, 0.5)
        self.assertIsNone(c.precision)
        self.assertIsNone(c.recall)
        self.assertIsNone(score.best_threshold(rows))
        code, out, _ = run_main(score, [path])
        self.assertEqual(code, 0)
        self.assertIn("n/a", out)

    def test_max_list_says_what_is_hidden(self):
        path = self.dir / "many.csv"
        path.write_text("item,gold,score\n" + "".join(f"i{n},0,0.9\n" for n in range(5)),
                        encoding="utf-8")
        _, out, _ = run_main(score, [path, "--max-list", "2"])
        self.assertIn("False positives (5):", out)
        self.assertIn("3 more not shown", out)

    def test_non_utf8_file_is_an_input_error_and_bom_is_accepted(self):
        latin = self.dir / "latin1.csv"
        latin.write_bytes(b"item,gold,score\ncaf\xe9,1,0.9\nb,0,0.1\n")
        code, out, err = run_main(score, [latin])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("not UTF-8", err)
        self.assertIn("0xe9", err)
        self.assertNotIn("Traceback", err)
        jsonl = self.dir / "latin1.jsonl"
        jsonl.write_bytes(b'{"item": "caf\xe9", "gold": 1, "score": 0.9}\n')
        self.assertEqual(run_main(score, [jsonl])[0], 2)
        bom = self.dir / "bom.csv"
        bom.write_bytes(b"\xef\xbb\xbf" + CSV.encode("utf-8"))
        code, out, err = run_main(score, [bom, "--json"])
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["rows"], 6)

    def test_bad_input_is_rejected(self):
        for body in ("item,gold,score\na,maybe,0.5\n", "item,gold,score\na,1,\n",
                     "item,label,score\na,1,0.5\n", "item,gold,score\na,1,nan\n"):
            path = self.dir / "bad.csv"
            path.write_text(body, encoding="utf-8")
            code, out, err = run_main(score, [path])
            self.assertEqual(code, 2, body)
            self.assertIn("error:", err)
        self.assertEqual(run_main(score, [self.dir / "missing.csv"])[0], 2)


if __name__ == "__main__":
    unittest.main()
