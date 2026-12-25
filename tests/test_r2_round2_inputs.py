"""Round 2 inputs and analysis wrapper (build_r2_round2_inputs.py, analyze_r2_round2.py). Committed files are checked against the protocol; the calibration
draw logic is checked on a synthetic frame; the wrapper is checked against the round-1 result on the same ratings. No model is called."""
import csv, hashlib, json, os, random, shutil, sys, tempfile, unittest
from collections import Counter
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path.insert(0, ROOT)
import analyze_r2_replication as A
import analyze_r2_round2 as W
import build_r2_round2_inputs as I
import build_r2_round2_sheets as S

R2 = "results/r2_replication/round2"
PROTO2 = open("results/r2_replication/PROTOCOL_ROUND2.md").read()
load = lambda p: [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


class CommittedInputs(unittest.TestCase):
    def test_hashes_are_the_ones_in_the_protocol_and_the_tools(self):
        for f, h in S.PINS2.items(): self.assertEqual(S.sha1(f), h, f); self.assertIn(h, PROTO2, f)
        self.assertEqual(A.ITEMS_SHA1, S.sha1("results/r2_replication/items_r2_replication.jsonl"))

    def test_frame_is_the_200_offensive_and_30_bridge_rows_of_round_one(self):
        f2 = load(S.FRAME2); f1 = load("results/r2_replication/rating_frame.jsonl"); self.assertEqual(len(f2), 230)
        self.assertEqual(Counter((r["part"], r["stratum"]) for r in f2), {("A", "offensive_ambiguous"): 100, ("A", "offensive_non_ambiguous"): 100, ("bridge", "offensive_ambiguous"): 20, ("bridge", "offensive_non_ambiguous"): 10})
        self.assertEqual({tuple(r.items()) for r in f2} - {tuple(r.items()) for r in f1}, set())                       # no new draw: every row is a round-1 row
        self.assertEqual(len({r["item_id"] for r in f2}), 230)

    def test_offensive_items_are_unchanged_lines_of_the_round_one_items(self):
        src = open("results/r2_replication/items_r2_replication.jsonl", "rb").read().splitlines(keepends=True)
        sub = open(S.ITEMS2, "rb").read().splitlines(keepends=True); self.assertEqual(len(sub), 400)
        self.assertEqual([l for l in src if json.loads(l)["stratum"].startswith("offensive")], sub)
        self.assertEqual({r["item_id"] for r in load(S.FRAME2) if r["part"] == "A"}, {i["item_id"] for i in map(json.loads, sub) if i["mr"] == "R2"})

    def test_calibration_sets(self):
        sample = {i["post_id"] for i in load("results/r2_replication/items_r2_replication.jsonl")}; practice = {r["post_id"] for r in load("results/r2_replication/practice_items.jsonl")}
        c1, c2 = load(S.CAL_ITEMS[1]), load(S.CAL_ITEMS[2])
        for c in (c1, c2):
            self.assertEqual(len(c), 30); self.assertEqual(Counter(r["stratum"] for r in c), {"offensive_ambiguous": 10, "offensive_non_ambiguous": 10, "hatespeech": 10})
            self.assertEqual(len({r["post_id"] for r in c}), 30); self.assertFalse({r["post_id"] for r in c} & (sample | practice))
            for r in c: self.assertEqual(sorted(r), ["post_id", "stratum", "text"]); self.assertNotIn("http", r["text"].lower()); self.assertNotRegex(r["text"], r"@\w")
        self.assertFalse({r["post_id"] for r in c1} & {r["post_id"] for r in c2})
        self.assertFalse({r["text"] for r in c1 + c2} & {i["text"] for i in load("results/r2_replication/items_r2_replication.jsonl")})

    def test_protocol_draft_says_what_the_task_asked(self):
        for must in ("The round-1 results have been seen", "Random(44)", "Random(45)", "80%", "0.60", "no third attempt", "stop and report", "new secret", "230 rows", "no new model call",
                     "locked", "neither round is the primary analysis", "none an author", "No ethics-committee review was requested"):
            self.assertIn(must.lower(), PROTO2.lower(), must)


class DrawLogic(unittest.TestCase):
    def frame(self): return {s: [(k, f"text {s} {k}", None) for k in range(100, 160)] for s in ("offensive_ambiguous", "offensive_non_ambiguous", "hatespeech", "normal")}

    def test_ten_per_stratum_outside_used_posts_and_seeded_per_stratum(self):
        fr = self.frame(); used = {f"davidson2017_{k}" for k in range(100, 120)}; c = I.calibration(fr, used, 44)
        self.assertEqual(Counter(r["stratum"] for r in c), {"offensive_ambiguous": 10, "offensive_non_ambiguous": 10, "hatespeech": 10}); self.assertFalse({r["post_id"] for r in c} & used)
        for s in I.CAL:                                                                                         # a new Random(44) for each stratum
            pool = [k for k, _, _ in fr[s] if f"davidson2017_{k}" not in used]
            self.assertEqual([r["post_id"] for r in c if r["stratum"] == s], [f"davidson2017_{k}" for k in sorted(random.Random(44).sample(sorted(pool), 10))])
        self.assertEqual(c, I.calibration(fr, used, 44)); self.assertNotEqual(c, I.calibration(fr, used, 45))

    def test_second_calibration_excludes_the_first(self):
        fr = self.frame(); c1 = I.calibration(fr, set(), 44); c2 = I.calibration(fr, {r["post_id"] for r in c1}, 45); self.assertFalse({r["post_id"] for r in c1} & {r["post_id"] for r in c2})

    def test_frame_round2_keeps_offensive_part_a_and_bridge_only(self):
        rows = [{"item_id": "a", "part": "A", "stratum": "hatespeech"}, {"item_id": "b", "part": "A", "stratum": "offensive_ambiguous"}, {"item_id": "c", "part": "B", "stratum": "normal"},
                {"item_id": "d", "part": "bridge", "stratum": "offensive_non_ambiguous"}]
        self.assertEqual([r["item_id"] for r in I.frame_round2(rows)], ["b", "d"])


class Wrapper(unittest.TestCase):
    def test_primary_criterion(self):
        for k, g, want in ((0.60, 0.10, True), (0.10, 0.60, True), (0.59, 0.59, False), (0.0, None, False), (None, 0.7, True)):
            self.assertEqual(W.primary_criterion({"n": 230, "cohen_kappa": k, "gwet_ac1": g, "percent_agreement": 0.5})["met"], want)

    def test_unchanged_analysis_on_round_one_ratings_of_the_same_posts(self):
        """The wrapper runs the same analyse(): on the round-1 ratings of the 230 round-2 posts it reproduces H1, H2, H3 and the section 7 reading of round 1."""
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True)
        hx = {i["item_id"]: i["post_id"] for i in load("items_llm600.jsonl")}; it = {i["item_id"]: i["post_id"] for i in load(S.ITEMS2)}
        keep = {it[r["item_id"]] if r["part"] == "A" else hx[r["item_id"]] for r in load(S.FRAME2)}
        rows = [r for r in csv.DictReader(open("results/r2_replication/ratings_final.csv")) if r["post_id"] in keep]; self.assertEqual(len(rows), 230)
        p = os.path.join(d, "r.csv")
        with open(p, "w", newline="") as f: w = csv.DictWriter(f, fieldnames=["post_id", "rater1", "rater2", "adjudicator"]); w.writeheader(); w.writerows(rows)
        sys.argv = ["x", "--ratings", p, "--out-dir", d, "--allow-draft"]
        import io, contextlib
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()): W.main()
        r = json.load(open(os.path.join(d, "analysis_round2.json"))); m = json.load(open("results/r2_replication/analysis.json"))
        self.assertEqual(r["H1"], m["H1"]); self.assertEqual(r["reading"], m["reading"]); self.assertEqual(r["n_part_a_posts"], 200)
        for n in A.DECIDING: self.assertEqual(r["H2"][n], m["H2"][n]); self.assertEqual(r["H3"][n], m["H3"][n])
        self.assertEqual(r["ratings"]["agreement_before_adjudication"]["n"], 230); self.assertIn("NOT A RESULT", " ".join(r["status"]))
        self.assertEqual(r["round2"]["primary_analysis_criterion"]["met"], False)                                  # round-1 raters: kappa far below 0.60
        md = open(os.path.join(d, "RESULTS_ROUND2.md")).read()
        for must in ("round 2: results", "neither round is the primary analysis", "Round 1 and round 2 side by side", "always reported next to this round"): self.assertIn(must, md)

    def test_gate_refuses_a_draft_protocol_without_allow_draft(self):
        sys.argv = ["x", "--ratings", "results/r2_replication/ratings_final.csv", "--out-dir", tempfile.mkdtemp()]
        with self.assertRaises(SystemExit): W.main()


class Safety(unittest.TestCase):
    def test_no_model_call(self):
        for f in ("build_r2_round2_inputs.py", "build_r2_round2_sheets.py", "analyze_r2_round2.py"):
            src = open(f).read()
            for bad in ("urllib", "requests", "ollama", "openai"): self.assertNotIn(bad, src, f)

    def test_round_two_writes_only_under_round2_folders_and_never_round_one_ones(self):
        self.assertEqual((S.MAT, S.PRIV), ("results/r2_replication/materials/round2", "results/r2_replication/private/round2"))
        import build_r2_rating_sheets as B1
        self.assertNotEqual(S.PRIV, f"{B1.D}/private"); self.assertTrue(S.PRIV.startswith(f"{B1.D}/private/")); self.assertTrue(S.R2.startswith(B1.D + "/round2"))
        import subprocess
        if subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], capture_output=True).returncode != 0: self.skipTest("no git repository (reviewer archive)")
        for f in (f"{S.PRIV}/secret.txt", f"{S.PRIV}/key.csv", f"{S.PRIV}/calibration1_key.csv", f"{S.MAT}/rater1.xlsx", f"{S.MAT}/adjudicator.xlsx", f"{S.MAT}/calibration1_rater1.xlsx", f"{S.MAT}/calibration1_differences.csv"):
            self.assertEqual(subprocess.run(["git", "check-ignore", "-q", f]).returncode, 0, f)
        for f in (S.LOCK, f"{S.R2}/calibration_attempt1.json", f"{S.R2}/ratings_final_round2.csv", f"{S.R2}/analysis_round2.json"):
            self.assertNotEqual(subprocess.run(["git", "check-ignore", "-q", f]).returncode, 0, f)


if __name__ == "__main__":
    unittest.main()
