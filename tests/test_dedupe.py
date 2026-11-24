import csv
import sys
import tempfile
import unittest
from pathlib import Path

from _util import load, run_main

dedupe = load("record-dedupe", "dedupe.py")

NAMES = ["John Smith", "john  smith", "Jon Smith", "Maria Garcia", "", "Smith, John",
         "Acme Trading LLC"]


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


class NormaliseAndScore(unittest.TestCase):
    def test_normalise(self):
        n = dedupe.normalise
        self.assertEqual(n("  ACME,  Ltd. "), "acme ltd")
        self.assertEqual(n("Jos\u00e9 O'Neil"), "jose o neil")
        self.assertEqual(n("\uff21cme"), "acme")  # full-width letter
        self.assertEqual(n("Acme Ltd", frozenset({"ltd"})), "acme")
        self.assertEqual(n("..."), "")

    def test_normalise_arabic_variants(self):
        n = dedupe.normalise
        # hamza on alef, vowel marks and tatweel are folded away
        self.assertEqual(n("\u0623\u062d\u0645\u064e\u062f"), "\u0627\u062d\u0645\u062f")
        self.assertEqual(n("\u0645\u062d\u0640\u0645\u062f"), "\u0645\u062d\u0645\u062f")
        # ta marbuta / ha and alef maqsura / ya compare equal
        self.assertEqual(n("\u0641\u0627\u0637\u0645\u0629"), n("\u0641\u0627\u0637\u0645\u0647"))
        self.assertEqual(n("\u0645\u0635\u0637\u0641\u0649"), n("\u0645\u0635\u0637\u0641\u064a"))

    def test_similarity(self):
        s = dedupe.similarity
        self.assertEqual(s("john smith", "john smith"), 1.0)
        self.assertEqual(s("", "john"), 0.0)
        self.assertAlmostEqual(s("smith john", "john smith"), 1.0)
        self.assertAlmostEqual(s("jon smith", "john smith"), s("john smith", "jon smith"))
        # by hand: characters 2*9/(9+10) = 18/19, tokens 2*1/(2+2) = 0.5
        self.assertAlmostEqual(s("jon smith", "john smith"), 0.6 * 18 / 19 + 0.4 * 0.5)
        self.assertLess(s("john smith", "maria garcia"), 0.5)


class Clustering(unittest.TestCase):
    def chain(self):
        # 0~1 and 1~2 look the same, but 0 and 2 are clearly different.
        return {(0, 1): 0.95, (1, 2): 0.93, (0, 2): 0.20}

    def test_chaining_guard_refuses_the_bridge(self):
        scores = self.chain()
        result = dedupe.cluster(3, scores, lambda i, j: scores[(i, j)], 0.90, 0.75)
        self.assertEqual(result.clusters, [[0, 1], [2]])
        self.assertEqual(len(result.refused), 1)
        i, j, score, worst = result.refused[0]
        self.assertEqual((i, j, score, worst), (1, 2, 0.93, 0.20))

    def test_without_guard_everything_chains_together(self):
        scores = self.chain()
        result = dedupe.cluster(3, scores, lambda i, j: scores[(i, j)], 0.90, 0.0)
        self.assertEqual(result.clusters, [[0, 1, 2]])
        self.assertEqual(result.refused, [])

    def test_guard_scores_pairs_that_blocking_never_compared(self):
        known = {(0, 1): 0.95, (1, 2): 0.93}
        asked = []

        def score_fn(i, j):
            asked.append((i, j))
            return 0.1

        result = dedupe.cluster(3, known, score_fn, 0.90, 0.75)
        self.assertEqual(asked, [(0, 2)])
        self.assertEqual(result.clusters, [[0, 1], [2]])

    def test_consistent_triangle_merges(self):
        scores = {(0, 1): 0.95, (1, 2): 0.93, (0, 2): 0.91, (2, 3): 0.5}
        result = dedupe.cluster(4, scores, lambda i, j: scores.get((i, j), 0.0),
                                0.90, 0.75)
        self.assertEqual(result.clusters, [[0, 1, 2], [3]])

    def test_blocking(self):
        norms = ["john smith", "jon smith", "maria garcia", "mario garzia", "zed"]
        pairs, skipped = dedupe.candidate_pairs(norms)
        self.assertEqual(pairs, {(0, 1), (2, 3)})
        self.assertEqual(skipped, 0)
        pairs, skipped = dedupe.candidate_pairs(norms, max_block=1)
        self.assertEqual(pairs, set())
        self.assertEqual(skipped, 3)  # the keys "smi", "mar", "gar"
        self.assertEqual(len(dedupe.all_pairs(5)), 10)


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.src = self.dir / "people.csv"
        with self.src.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["pid", "name"])
            writer.writerows([f"P{n}", name] for n, name in enumerate(NAMES, 1))
        self.clusters = self.dir / "clusters.csv"
        self.review = self.dir / "review.csv"
        self.args = [self.src, "--column", "name", "--id-column", "pid",
                     "--clusters-out", self.clusters, "--review-out", self.review]

    def test_run_function(self):
        rows = [{"name": n} for n in NAMES]
        res = dedupe.run(rows, "name")
        self.assertEqual((res.records, res.blank, res.unique), (7, 1, 5))
        self.assertEqual(res.clusters, 1)
        # rows are spreadsheet rows: header = 1, first record = 2
        self.assertEqual(sorted(r["row"] for r in res.cluster_rows), [2, 3, 7])
        self.assertEqual({r["cluster_size"] for r in res.cluster_rows}, {3})
        band = [(r["value_a"], r["value_b"], r["reason"]) for r in res.review_rows]
        self.assertIn(("John Smith", "Jon Smith", "review-band"), band)
        self.assertNotIn("Maria Garcia", {v for a, b, _ in band for v in (a, b)})

    def test_cli_writes_two_new_files_and_leaves_input_alone(self):
        original = self.src.read_bytes()
        code, out, err = run_main(dedupe, self.args)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.src.read_bytes(), original)
        self.assertIn("duplicate clusters: 1", out)
        clusters = read_csv(self.clusters)
        self.assertEqual(sorted(r["id"] for r in clusters), ["P1", "P2", "P6"])
        self.assertEqual({r["cluster_id"] for r in clusters}, {"1"})
        review = read_csv(self.review)
        self.assertTrue(all(0.75 <= float(r["score"]) < 0.90 for r in review))
        self.assertTrue(any({r["value_a"], r["value_b"]} >= {"Jon Smith"} for r in review))

    def test_cli_refuses_to_overwrite(self):
        self.assertEqual(run_main(dedupe, self.args)[0], 0)
        kept = self.clusters.read_bytes()
        code, _, err = run_main(dedupe, self.args)
        self.assertEqual(code, 2)
        self.assertIn("already exists", err)
        self.assertEqual(self.clusters.read_bytes(), kept)
        self.assertEqual(run_main(dedupe, self.args + ["--overwrite"])[0], 0)

    def test_cli_refuses_output_equal_to_input(self):
        original = self.src.read_bytes()
        code, _, _ = run_main(dedupe, [self.src, "--column", "name", "--overwrite",
                                       "--clusters-out", self.src,
                                       "--review-out", self.review])
        self.assertEqual(code, 2)
        self.assertEqual(self.src.read_bytes(), original)

    def test_cli_bad_column(self):
        code, _, err = run_main(dedupe, [self.src, "--column", "nope",
                                         "--clusters-out", self.clusters,
                                         "--review-out", self.review])
        self.assertEqual(code, 2)
        self.assertIn("no column", err)
        self.assertFalse(self.clusters.exists())

    def test_plug_in_scorer_and_chaining_guard_report(self):
        module = self.dir / "knacks_fake_scorer.py"
        module.write_text(
            "class Match:\n"
            "    def __init__(self, score):\n"
            "        self.score = score\n"
            "TABLE = {frozenset(('alpha one', 'alpha two')): 95,\n"
            "         frozenset(('alpha two', 'alpha three')): 93,\n"
            "         frozenset(('alpha one', 'alpha three')): 20}\n"
            "def compare(a, b):\n"
            "    return Match(TABLE.get(frozenset((a, b)), 0))\n", encoding="utf-8")
        src = self.dir / "alpha.csv"
        src.write_text("name\nalpha one\nalpha two\nalpha three\n", encoding="utf-8")
        sys.path.insert(0, str(self.dir))
        self.addCleanup(sys.path.remove, str(self.dir))
        self.addCleanup(sys.modules.pop, "knacks_fake_scorer", None)
        code, out, err = run_main(dedupe, [
            src, "--column", "name", "--scorer", "knacks_fake_scorer:compare",
            "--score-scale", "100", "--clusters-out", self.clusters,
            "--review-out", self.review])
        self.assertEqual(code, 0, err)
        self.assertEqual(sorted(r["value"] for r in read_csv(self.clusters)),
                         ["alpha one", "alpha two"])
        review = read_csv(self.review)
        self.assertEqual(len(review), 1)
        self.assertTrue(review[0]["reason"].startswith("chaining-guard"))
        self.assertIn("1 refused by the chaining guard", out)
        code, _, err = run_main(dedupe, [
            src, "--column", "name", "--scorer", "no_such_knacks_module:f",
            "--clusters-out", self.dir / "c2.csv", "--review-out", self.dir / "r2.csv"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
