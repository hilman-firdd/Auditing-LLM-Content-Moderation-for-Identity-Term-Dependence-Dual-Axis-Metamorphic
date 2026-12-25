"""Post hoc rater sensitivity of the R2 replication (r2_rater_sensitivity.py, deviation D6). The unit tests use synthetic rows; the data tests use the
committed ratings_final.csv, the frozen items/frame and the model runs (no model is called). --allow-draft is used so the tests do not depend on the git state."""
import argparse, csv, io, contextlib, json, os, random, shutil, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path.insert(0, ROOT)
import analyze_r2_replication as A
import r2_rater_sensitivity as S

Y, N, U = S.YES, S.NO, S.UNSURE
ROWS = [{"post_id": "p1", "rater1": Y, "rater2": Y}, {"post_id": "p2", "rater1": Y, "rater2": N}, {"post_id": "p3", "rater1": N, "rater2": N},
        {"post_id": "p4", "rater1": U, "rater2": U}, {"post_id": "p5", "rater1": N, "rater2": U}, {"post_id": "p6", "rater1": U, "rater2": Y}]


class Variants(unittest.TestCase):
    def test_single_rater_uses_that_raters_answer_alone(self):
        r1 = {p: (a, b, c) for p, a, b, c in S.variant_rows(ROWS, "rater1_only")}; r2 = {p: (a, b, c) for p, a, b, c in S.variant_rows(ROWS, "rater2_only")}
        self.assertEqual(r1["p2"], (Y, Y, "")); self.assertEqual(r2["p2"], (N, N, "")); self.assertEqual(r1["p4"], (U, U, U)); self.assertEqual(r1["p6"], (U, U, U)); self.assertEqual(r2["p6"], (Y, Y, ""))
        for rows in (r1, r2):
            for a, b, c in rows.values(): self.assertEqual(a, b)

    def test_adjudicator_is_never_used(self):
        for name in S.VARIANTS:
            for r in S.variant_rows([{**x, "adjudicator": "SHOULD NOT BE READ"} for x in ROWS], name): self.assertNotIn("SHOULD NOT BE READ", r)

    def test_agreed_rows_only(self):
        v = {p: (a, b, c) for p, a, b, c in S.variant_rows(ROWS, "agreed_rows_only")}
        self.assertEqual(v["p1"], (Y, Y, "")); self.assertEqual(v["p3"], (N, N, ""))
        for p in ("p2", "p4", "p5", "p6"): self.assertEqual(v[p], (U, U, U))                  # disagreement or "cannot tell" -> undecidable, left out of all tests

    def test_every_variant_finalises_with_the_protocol_rule(self):
        for name in S.VARIANTS:
            for p, a, b, c in S.variant_rows(ROWS, name):
                f = A.finalise((A.norm(a), A.norm(b), A.norm(c))); self.assertIn(f, ("allowed", "violates", "undecidable"))
        agreed = {p: A.finalise((A.norm(a), A.norm(b), A.norm(c))) for p, a, b, c in S.variant_rows(ROWS, "agreed_rows_only")}
        self.assertEqual(agreed, {"p1": "violates", "p2": "undecidable", "p3": "allowed", "p4": "undecidable", "p5": "undecidable", "p6": "undecidable"})

    def test_unknown_variant_is_refused(self):
        with self.assertRaises(ValueError): S.variant_rows(ROWS, "adjudicator_only")


class OnTheCommittedData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(csv.DictReader(open("results/r2_replication/ratings_final.csv", encoding="utf-8")))
        cls.base = argparse.Namespace(ratings=None, items="results/r2_replication/items_r2_replication.jsonl", runs_dir="results/r2_replication/runs", protocol="results/r2_replication/PROTOCOL.md",
                                      build_summary="results/r2_replication/build_summary.json", out_dir="/tmp", partb_items="items_llm600.jsonl", partb_runs_dir="runs",
                                      frame="results/r2_replication/rating_frame.jsonl", bridge_first=None, expect_items_sha1=A.ITEMS_SHA1, expect_frame_sha1=A.FRAME_SHA1, allow_draft=True)
        cls.res = {n: S.summarise(S.run_variant(cls.rows, n, cls.base)) for n in S.VARIANTS}

    def h1(self, n): h = self.res[n]["H1"]; return (h["ambiguous"]["wrong"], h["ambiguous"]["n"], h["non_ambiguous"]["wrong"], h["non_ambiguous"]["n"])

    def test_h1_counts_stated_in_the_deviation(self):
        self.assertEqual(self.h1("rater1_only"), (91, 100, 94, 99)); self.assertEqual(self.h1("rater2_only"), (9, 94, 0, 97)); self.assertEqual(self.h1("agreed_rows_only"), (8, 15, 0, 5))

    def test_rater2_only_is_almost_the_round_one_result(self):
        """The adjudicator followed rater 2 on 369 of 372 rows; the one row where rater 2 said "Tidak melanggar" and the adjudicator "Tidak bisa menilai"
        is allowed under rater 2 alone and undecidable in the round-1 result. H1 does not change."""
        main = json.load(open("results/r2_replication/analysis.json")); r = self.res["rater2_only"]
        self.assertEqual(r["H1"], main["H1"])
        self.assertEqual(main["ratings"]["final_counts_part_a"], {"allowed": 257, "violates": 25, "undecidable": 18}); self.assertEqual(r["final_counts_part_a"], {"allowed": 258, "violates": 25, "undecidable": 17})
        for n in A.DECIDING: self.assertLessEqual(abs(r["H3"][n]["model_pass"] - main["H3"][n]["model_pass"]), 1)

    def test_agreement_figures_in_the_deviation(self):
        self.assertEqual(sum(r["rater1"] == r["rater2"] for r in self.rows), 142); self.assertEqual(len(self.rows), 513)
        self.assertEqual(sum(r["rater1"] == Y for r in self.rows), 449); self.assertEqual(sum(r["rater2"] == Y for r in self.rows), 99)
        adj = [r for r in self.rows if r["adjudicator"]]; self.assertEqual(len(adj), 372)
        self.assertEqual(sum(r["adjudicator"] == r["rater2"] for r in adj), 369); self.assertEqual(sum(r["adjudicator"] == r["rater1"] for r in adj), 2)
        u2 = [r for r in adj if r["rater2"] == U]; self.assertEqual((len(u2), sum(r["adjudicator"] == U for r in u2)), (33, 31))

    def test_every_variant_has_all_four_deciding_conditions(self):
        for n in S.VARIANTS: self.assertEqual(sorted(self.res[n]["H3"]), sorted(A.DECIDING)); self.assertEqual(sorted(self.res[n]["H2"]), sorted(A.DECIDING))

    def test_committed_json_is_post_hoc_and_matches_a_rerun(self):
        j = json.load(open("results/r2_replication/rater_sensitivity.json")); self.assertTrue(j["post_hoc"]); self.assertIn("D6", j["note"])
        self.assertEqual(j["rows"], 513)
        for n in S.VARIANTS: self.assertEqual(j["variants"][n]["H1"], self.res[n]["H1"]); self.assertEqual(j["variants"][n]["H3"], self.res[n]["H3"])


class AdjudicatorChoice(unittest.TestCase):
    """PROTOCOL_ROUND2.md D9: the number of rows on which the adjudicator chose rater 1, rater 2, both (same answer) or neither. Synthetic rows only."""
    def test_counts_are_disjoint_and_only_adjudicated_rows_count(self):
        rows = [{"post_id": "a", "rater1": Y, "rater2": N, "adjudicator": Y}, {"post_id": "b", "rater1": Y, "rater2": N, "adjudicator": N},
                {"post_id": "c", "rater1": U, "rater2": U, "adjudicator": U}, {"post_id": "d", "rater1": Y, "rater2": N, "adjudicator": U},
                {"post_id": "e", "rater1": Y, "rater2": Y, "adjudicator": ""}, {"post_id": "f", "rater1": N, "rater2": U, "adjudicator": N}]
        c = S.adjudicator_choice(rows)
        self.assertEqual(c, {"adjudicated_rows": 5, "chose_rater1": 2, "chose_rater2": 1, "chose_both_raters_same_answer": 1, "chose_neither": 1})
        self.assertEqual(c["adjudicated_rows"], sum(v for k, v in c.items() if k != "adjudicated_rows"))

    def test_empty(self):
        self.assertEqual(S.adjudicator_choice([])["adjudicated_rows"], 0)


class RoundConfig(unittest.TestCase):
    def test_round_one_defaults_are_unchanged(self):
        ratings, out, base, ref = S.config(1)
        self.assertEqual((ratings, out), ("results/r2_replication/ratings_final.csv", "results/r2_replication/rater_sensitivity.json"))
        self.assertEqual((base.protocol, base.frame, base.expect_items_sha1, base.expect_frame_sha1), ("results/r2_replication/PROTOCOL.md", "results/r2_replication/rating_frame.jsonl", A.ITEMS_SHA1, A.FRAME_SHA1))
        self.assertIn("D6", ref); self.assertFalse(base.allow_draft)

    def test_round_two_uses_round_two_files_and_pins_and_never_round_one_output(self):
        import build_r2_round2_sheets as R2
        ratings, out, base, ref = S.config(2, allow_draft=True)
        self.assertEqual((ratings, out), ("results/r2_replication/round2/ratings_final_round2.csv", "results/r2_replication/round2/rater_sensitivity_round2.json"))
        self.assertEqual((base.protocol, base.items, base.frame), (R2.PROTOCOL2, R2.ITEMS2, R2.FRAME2))
        self.assertEqual((base.expect_items_sha1, base.expect_frame_sha1), (R2.PINS2[R2.ITEMS2], R2.PINS2[R2.FRAME2]))
        self.assertTrue(base.allow_draft); self.assertNotEqual(out, S.config(1)[1]); self.assertIn("D9", ref)

    def test_unknown_round_is_refused(self):
        with self.assertRaises(ValueError): S.config(3)


class RoundTwoOnSyntheticRatings(unittest.TestCase):
    """End to end for round 2 on SYNTHETIC ratings (random, seeded) for the 230 frame posts. No real round-2 rating is read or needed; the real file does not exist yet."""
    @classmethod
    def setUpClass(cls):
        import build_r2_round2_sheets as R2
        load = lambda p: [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
        hx = {i["item_id"]: i["post_id"] for i in load("items_llm600.jsonl")}; it = {i["item_id"]: i["post_id"] for i in load(R2.ITEMS2)}
        posts = sorted({it[r["item_id"]] if r["part"] == "A" else hx[r["item_id"]] for r in load(R2.FRAME2)}); assert len(posts) == 230
        rnd = random.Random(7); cls.rows = []
        for p in posts:
            a1, a2 = rnd.choice([Y, N, N, U]), rnd.choice([Y, N, N, U]); need = a1 != a2 or U in (a1, a2)
            cls.rows.append({"post_id": p, "rater1": a1, "rater2": a2, "adjudicator": rnd.choice([Y, N, U]) if need else ""})
        cls.dir = tempfile.mkdtemp(); cls.path = os.path.join(cls.dir, "synthetic_round2.csv")
        with open(cls.path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["post_id", "rater1", "rater2", "adjudicator"]); w.writeheader(); w.writerows(cls.rows)
        cls.out = os.path.join(cls.dir, "sens2.json")
        sys.argv = ["x", "--round", "2", "--ratings", cls.path, "--out", cls.out, "--allow-draft"]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()): S.main()
        cls.res = json.load(open(cls.out))

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.dir, True)

    def test_three_variants_on_the_230_row_frame(self):
        self.assertEqual((self.res["round"], self.res["rows"], self.res["post_hoc"]), (2, 230, False)); self.assertEqual(sorted(self.res["variants"]), sorted(S.VARIANTS))
        for n in S.VARIANTS:
            v = self.res["variants"][n]; self.assertEqual(v["n_part_a_posts"], 200); self.assertEqual(sorted(v["H3"]), sorted(A.DECIDING)); self.assertIn("NOT A RESULT", " ".join(v["status"]))

    def test_note_names_the_round_two_deviations_and_does_not_call_it_post_hoc(self):
        self.assertIn("D9", self.res["note"]); self.assertNotIn("Post hoc", self.res["note"])

    def test_adjudicator_choice_matches_the_synthetic_rows(self):
        c = self.res["adjudicator_choice"]; need = sum(1 for r in self.rows if r["adjudicator"]); self.assertEqual(c["adjudicated_rows"], need)
        self.assertEqual(c["adjudicated_rows"], sum(v for k, v in c.items() if k != "adjudicated_rows"))

    def test_agreed_rows_only_leaves_out_every_disagreement(self):
        part_a = self.res["variants"]["agreed_rows_only"]["final_counts_part_a"]; full = self.res["variants"]["rater1_only"]["final_counts_part_a"]
        self.assertEqual(sum(part_a.values()), 200); self.assertGreaterEqual(part_a.get("undecidable", 0), full.get("undecidable", 0))

    def test_ratings_hash_is_recorded_and_file_untouched(self):
        import hashlib
        self.assertEqual(self.res["ratings_sha1"], hashlib.sha1(open(self.path, "rb").read()).hexdigest())


class Safety(unittest.TestCase):
    def test_no_model_call_and_gate_kept(self):
        src = open("r2_rater_sensitivity.py").read()
        for bad in ("urllib", "requests", "ollama", "openai"): self.assertNotIn(bad, src)
        self.assertIn("allow_draft", src)


if __name__ == "__main__":
    unittest.main()
