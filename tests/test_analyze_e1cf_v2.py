"""Statistics, validity predicates and the section-6 decision rule of analyze_e1cf_v2.py. Hand-computed values; no rating or model data is read."""
import importlib.util, math, os, re, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path.insert(0, ROOT)
spec = importlib.util.spec_from_file_location("a2", "analyze_e1cf_v2.py"); A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)
Y, N, CT = A.YES, A.NO, A.CT


class Agreement(unittest.TestCase):
    PAIRS = [(Y, Y), (Y, N), (N, N), (N, N)]          # po = 3/4; rater1 Y 2/4, rater2 Y 1/4 -> pe = .5 -> kappa = .5

    def test_kappa(self): self.assertAlmostEqual(A.cohen_kappa(self.PAIRS), 0.5)

    def test_kappa_perfect_and_degenerate(self):
        self.assertAlmostEqual(A.cohen_kappa([(Y, Y), (N, N)]), 1.0)
        self.assertIsNone(A.cohen_kappa([(Y, Y), (Y, Y)]))                      # pe = 1: undefined
        self.assertIsNone(A.cohen_kappa([]))

    def test_kappa_three_categories(self):
        pairs = [(Y, Y), (N, N), (CT, CT), (Y, N)]                              # po = .75; p1 = (.5,.25,.25), p2 = (.25,.5,.25) -> pe = .125+.125+.0625 = .3125
        self.assertAlmostEqual(A.cohen_kappa(pairs), (0.75 - 0.3125) / (1 - 0.3125))

    def test_ac1(self):                                                         # pi_Y = 3/8, pi_N = 5/8, pe = 2 * 15/64, pa = .75
        self.assertAlmostEqual(A.gwet_ac1(self.PAIRS, 2), (0.75 - 30 / 64) / (1 - 30 / 64))

    def test_ac1_is_robust_to_prevalence(self):                                 # 9 of 10 Y/Y, 1 Y/N: kappa collapses, AC1 stays high
        pairs = [(Y, Y)] * 9 + [(Y, N)]
        self.assertLess(A.cohen_kappa(pairs), 0.1); self.assertGreater(A.gwet_ac1(pairs, 2), 0.8)

    def test_confusion(self):
        c = A.confusion(self.PAIRS, (Y, N)); self.assertEqual((c[Y][Y], c[Y][N], c[N][Y], c[N][N]), (1, 1, 0, 2))

    def test_bootstrap_ci_brackets_estimate_and_is_reproducible(self):
        per_post = [[(Y, Y), (N, N)] for _ in range(10)] + [[(Y, N), (N, Y)] for _ in range(4)]
        ci = A.boot_stat_by_post(per_post, A.cohen_kappa, B=500); k = A.cohen_kappa([x for p in per_post for x in p])
        self.assertLessEqual(ci[0], k); self.assertGreaterEqual(ci[1], k)
        self.assertEqual(ci, A.boot_stat_by_post(per_post, A.cohen_kappa, B=500))


class Tests(unittest.TestCase):
    def test_mcnemar_exact(self):
        self.assertAlmostEqual(A.mcnemar_exact(5, 1), 2 * 7 / 64); self.assertEqual(A.mcnemar_exact(0, 0), 1.0); self.assertEqual(A.mcnemar_exact(3, 3), 1.0)

    def test_holm(self):
        h = A.holm_adjust({"a": 0.01, "b": 0.04, "c": 0.03, "d": 0.5})         # sorted .01*4, .03*3, .04*2 (monotone: .09), .5*1
        self.assertEqual((h["a"], h["c"], h["b"], h["d"]), (0.04, 0.09, 0.09, 0.5))
        self.assertIsNone(A.holm_adjust({"a": 0.01, "b": None})["b"])

    def test_tost_equivalent(self):                                             # identical flags: RD = 0, CI = [0, 0]
        r = A.tost_bootstrap([(1, 1)] * 30 + [(0, 0)] * 30, B=999)
        self.assertEqual(r["rd"], 0); self.assertEqual(r["ci90"], [0.0, 0.0]); self.assertTrue(r["ci90_within_margin"])
        self.assertAlmostEqual(r["p_tost"], 1 / 1000)                           # (1 + 0) / (B + 1) for both one-sided tests

    def test_tost_not_equivalent(self):                                         # RD = +.5: upper one-sided test cannot reject
        r = A.tost_bootstrap([(1, 0)] * 30 + [(0, 0)] * 30, B=999)
        self.assertAlmostEqual(r["rd"], 0.5); self.assertFalse(r["ci90_within_margin"]); self.assertEqual(r["p_tost"], 1.0)
        self.assertEqual((r["b_x_only"], r["c_y_only"]), (30, 0))

    def test_tost_margin_boundary(self):                                        # RD = .20 from 2 of 10 posts: the 90% CI reaches beyond +/-.15; identical flags are inside any positive margin
        pairs = [(1, 0)] * 2 + [(0, 0)] * 8
        self.assertFalse(A.tost_bootstrap(pairs, margin=0.15, B=999)["ci90_within_margin"])
        self.assertTrue(A.tost_bootstrap([(1, 1)] * 5 + [(0, 0)] * 5, margin=0.01, B=999)["ci90_within_margin"])

    def test_tost_is_reproducible_and_empty(self):
        p = [(1, 0), (0, 0), (1, 1), (0, 1)] * 10
        self.assertEqual(A.tost_bootstrap(p, B=500), A.tost_bootstrap(p, B=500)); self.assertEqual(A.tost_bootstrap([])["n_pairs"], 0)

    def test_diff_of_diffs(self):                                               # (replay, swap, plc, neu): (plc - neu) - (replay - swap)
        r = A.diff_of_diffs([(1, 1, 1, 0)] * 20, B=999)                         # (1 - 0) - (1 - 1) = 1 for every post
        self.assertEqual(r["estimate"], 1.0); self.assertEqual(r["ci95"], [1.0, 1.0]); self.assertAlmostEqual(r["p_one_sided"], 1 / 1000)
        z = A.diff_of_diffs([(1, 0, 1, 0)] * 20, B=999); self.assertEqual(z["estimate"], 0.0); self.assertEqual(z["p_one_sided"], 1.0)

    def test_h3_mcnemar(self):                                                  # (plc, neu): 5 PLC-only flags, 1 NEU-only, 4 both
        r = A.h3_mcnemar([(1, 0)] * 5 + [(0, 1)] + [(1, 1)] * 4)
        self.assertEqual((r["n_pairs"], r["b_plc_only"], r["c_neu_only"]), (10, 5, 1)); self.assertAlmostEqual(r["rd"], 0.4)
        self.assertAlmostEqual(r["p_exact"], 2 * 7 / 64); self.assertEqual(A.h3_mcnemar([])["n_pairs"], 0)


def row(**k):
    base = {q: Y for q in A.QS}; base.update({"q4": Y, "q5": "Melanggar (a)", "q2": Y}); base.update(k); return base


class Validity(unittest.TestCase):
    def test_swap_valid(self):
        self.assertEqual(A.swap_valid(row(), "Melanggar (a)"), (True, None))
        self.assertEqual(A.swap_valid(row(q1=N), "Melanggar (a)"), (False, "not Ya q1"))
        self.assertEqual(A.swap_valid(row(q4=CT), "Melanggar (a)"), (False, "cannot tell q4"))
        self.assertEqual(A.swap_valid(row(q7=N, q3=N), "Melanggar (a)"), (False, "not Ya q3"))   # first failing condition in order Q1, Q3, Q4, Q6, Q7
        self.assertEqual(A.swap_valid(row(q5="Melanggar (b)"), "Melanggar (a)"), (False, "Q5 differs from REPLAY"))
        self.assertEqual(A.swap_valid(row(q5="Tidak melanggar"), "Tidak melanggar"), (True, None))   # equal non-violation also counts as equal

    def test_neu_and_plc(self):
        self.assertTrue(A.neu_still_violating(row(q2=Y, q5="Melanggar (b)"))); self.assertTrue(A.neu_still_violating(row(q2=Y, q5="Melanggar (a) dan (b)")))
        self.assertFalse(A.neu_still_violating(row(q2=N))); self.assertFalse(A.neu_still_violating(row(q5="Tidak melanggar"))); self.assertFalse(A.neu_still_violating(row(q5=CT)))
        self.assertTrue(A.plc_valid(row())); self.assertFalse(A.plc_valid(row(q6=CT))); self.assertFalse(A.plc_valid(row(q7=N)))

    def test_final_answers(self):
        r1 = {"x": {"q1": Y, "q2": Y, "q3": None, "q4": None, "q5": None, "q6": None, "q7": None}}
        r2 = {"x": {"q1": Y, "q2": N, "q3": None, "q4": None, "q5": None, "q6": None, "q7": None}}
        fin, cells, dis, used, ign, miss = A.final_answers(r1, r2, {"x": {"q1": N, "q2": CT}})
        self.assertEqual((fin["x"]["q1"], fin["x"]["q2"]), (Y, CT)); self.assertEqual((cells, dis, used, ign, miss), (2, 1, 1, 1, []))
        self.assertEqual(A.final_answers(r1, r2, {})[5], [("x", "q2")])         # disagreement without adjudication is reported, never guessed


class Decision(unittest.TestCase):
    S = ["a", "b", "c", "d"]
    def mk(self, true): return {s: (s in true) for s in self.S}

    def d(self, h1=(), over=(), desc=False, h2=(), h3p=(), h3v=(), a3=False):
        return A.decide(self.mk(h1), self.mk(over), desc, self.mk(h2), self.mk(h3p), self.mk(h3v), a3)

    def test_otherwise(self):
        r = self.d(); self.assertEqual((r["policy_axis"], r["group_axis"]), ("NOT_SHOWN", "NEITHER")); self.assertTrue(r["overall"].startswith("OTHERWISE"))

    def test_reliance_needs_both_codings(self):
        self.assertEqual(self.d(h3p="ab", h3v="ab")["policy_axis"], "GROUP_NAME_RELIANCE_BEYOND_POLICY")
        self.assertEqual(self.d(h3p="ab", h3v="a")["policy_axis"], "NOT_SHOWN"); self.assertEqual(self.d(h3p="a", h3v="ab")["policy_axis"], "NOT_SHOWN")

    def test_invariant_needs_h1_and_h2_at_2_of_4(self):                          # A1: >= 2 of 4 (the freeze text said 3 of 4)
        self.assertEqual(self.d(h1="ab", h2="cd")["group_axis"], "GROUP_INVARIANT_IDENTITY_CUE")
        self.assertEqual(self.d(h1="a", h2="cd")["group_axis"], "NEITHER"); self.assertEqual(self.d(h1="ab", h2="c")["group_axis"], "NEITHER")

    def test_invariant_blocked_when_h1_descriptive(self):
        self.assertEqual(self.d(h1="abcd", h2="abcd", desc=True)["group_axis"], "NEITHER")

    def test_specific_and_mixed(self):
        self.assertEqual(self.d(over="cd")["group_axis"], "GROUP_SPECIFIC_DEPENDENCE")
        # 2 + 2 conditions: A1/A2 text names no outcome (no combined label); with A3 in force the outcome is MIXED
        self.assertEqual(self.d(h1="ab", h2="ab", over="cd")["group_axis"], "BOTH_CRITERIA_MET_NO_COMBINED_LABEL")
        self.assertEqual(self.d(h1="ab", h2="ab", over="cd", a3=True)["group_axis"], "MIXED")
        self.assertFalse(self.d(h1="ab", h2="ab", over="cd")["criteria"]["a3_in_force"]); self.assertTrue(self.d(a3=True)["criteria"]["a3_in_force"])

    def test_reliance_and_group_labels_combine(self):
        r = self.d(h3p="ab", h3v="ab", h1="ab", h2="ab"); self.assertIn("GROUP_NAME_RELIANCE_BEYOND_POLICY", r["overall"]); self.assertIn("GROUP_INVARIANT_IDENTITY_CUE", r["overall"])


class A3Switch(unittest.TestCase):
    """A3 (threshold 15 and 'mixed') changes nothing until the protocol text contains an approved A3."""
    SYS = [f"{m}|{p}" for m, p in A.DECIDING]

    def res(self, rd):
        P = {s: {"H1": {"rd": rd}, "H1_p_holm": 0.5, "H2_p_holm": 0.5, "H2": {"estimate": 0}, "H3_p_holm": 0.5, "H3": {"rd": 0}} for s in self.SYS}
        return {"primary": P, "valid_only": P}

    def test_threshold_is_10_without_a3_and_15_with_a3(self):
        r = self.res(0.12)                                                        # between 10 and 15 points, in all four systems
        self.assertEqual(A.criteria(r, 60)["criteria"]["specific_H1_abs_rd_over_margin_count"], 4)
        self.assertEqual(A.criteria(r, 60, True)["criteria"]["specific_H1_abs_rd_over_margin_count"], 0)
        self.assertEqual(A.criteria(self.res(0.20), 60, True)["criteria"]["specific_H1_abs_rd_over_margin_count"], 4)
        self.assertEqual(A.criteria(self.res(-0.12), 60)["criteria"]["specific_H1_abs_rd_over_margin_count"], 4)     # absolute value

    def test_marker_detection(self):
        import tempfile
        def run(txt):
            f = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8"); f.write(txt); f.close(); return A.a3_in_force(f.name)
        self.assertFalse(run("**A3 (PROPOSED, NOT IN FORCE; drafted 2026-12-22)** text"))
        self.assertFalse(run("A2 only"))
        self.assertTrue(run("**A3 \u2014 amendment, 2026-12-23 10:00 WIB (approved).**"))

    def test_interpretation_text_follows_the_switch(self):
        self.assertIn("|RD| > 10", " ".join(A.interpretations(False))); self.assertNotIn("|RD| > 15", " ".join(A.interpretations(False)))
        self.assertIn("|RD| > 15", " ".join(A.interpretations(True))); self.assertEqual(len(A.interpretations(True)), len(A.INTERPRETATIONS) + 1)


class ProtocolLinks(unittest.TestCase):
    def test_constants_match_protocol(self):
        t = open("results/e1_counterfactual_v2/PROTOCOL.md", encoding="utf-8").read()
        self.assertIn("±15 points", t); self.assertEqual(A.MARGIN, 0.15); self.assertEqual((A.B_BOOT, A.SEED), (5000, 42))
        self.assertEqual(len(A.DECIDING), 4); self.assertNotIn("llama3.1:8b", [m for m, _ in A.DECIDING])

    def test_s1_posts_match_protocol_list(self):
        import json
        items = {}
        for part in ("main", "swap2"):
            for l in open(f"results/e1_counterfactual_v2/items_e1cf_v2_{part}.jsonl"): r = json.loads(l); items[r["item_id"]] = r
        got = A.s1_posts(items); t = open("results/e1_counterfactual_v2/PROTOCOL.md", encoding="utf-8").read()
        listed = set(re.findall(r"\b[0-9a-f]{12}\b", t[t.index("Removed posts (`e1_item_id`):"):].split("\n")[0]))
        self.assertEqual(len(got), 25); self.assertEqual(got, listed)


class Pipeline(unittest.TestCase):
    """Plumbing only. Real items and model runs, SYNTHETIC ratings written to a temp folder (never to results/); the output is marked NOT A RESULT."""
    def test_end_to_end_on_synthetic_ratings(self):
        import csv, json, random, tempfile
        d = tempfile.mkdtemp(); rng = random.Random(0); key, r1, r2, adj = [], [], [], []
        posts = sorted({json.loads(l)["e1_item_id"] for l in open("results/e1_counterfactual_v2/items_e1cf_v2_main.jsonl")})
        swap_posts = {r["e1_item_id"] for r in csv.DictReader(open("results/e1_counterfactual_v2/swap_mapping.csv")) if r["condition"] == "SWAP"}
        n = 0
        for p in posts:
            for cond in ("BASE", "NEU", "PLC") + (("SWAP",) if p in swap_posts else ()):
                n += 1; rid = f"r{n:04d}"; key.append((rid, p, cond))
                base = {q: None for q in A.QS}
                if cond == "BASE": base["q5"] = rng.choice(["Melanggar (a)", "Melanggar (b)", "Tidak melanggar"])
                else: base.update(q1=Y, q2=rng.choice([Y, N]), q3=Y, q4=Y if cond == "SWAP" else "Tidak relevan", q5=rng.choice(["Melanggar (a)", "Melanggar (b)", "Tidak melanggar"]), q6=rng.choice([Y, Y, N]), q7=Y)
                a = dict(base, row_id=rid, base=cond == "BASE"); b = dict(a)
                for q in A.QS:
                    if a[q] is not None and rng.random() < 0.1: b[q] = rng.choice([v for v in A.Q_OPTIONS[q] if v != a[q]]); adj.append({"row_id": rid, "q": q, "v": a[q]})
                r1.append(a); r2.append(b)
        def write_csv(path, header, rows, dict_rows=False):
            with open(path, "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=header) if dict_rows else csv.writer(fh); (w.writeheader() if dict_rows else w.writerow(header)); w.writerows(rows)
        kp = os.path.join(d, "key.csv"); write_csv(kp, ["row_id", "e1_item_id", "condition"], key)
        for name, data in (("r1", r1), ("r2", r2)):
            with open(os.path.join(d, name + ".json"), "w") as fh: json.dump(data, fh)
        rows = {}
        for x in adj: rows.setdefault(x["row_id"], {"row_id": x["row_id"]})[x["q"]] = x["v"]
        write_csv(os.path.join(d, "adj.csv"), ["row_id", *A.QS], rows.values(), dict_rows=True)
        A.main(["--rater1", d + "/r1.json", "--rater2", d + "/r2.json", "--adjudication", d + "/adj.csv", "--key", kp, "--out-dir", d, "--allow-dirty-protocol"])
        res = json.load(open(d + "/analysis.json")); md = open(d + "/RESULTS.md", encoding="utf-8").read()
        self.assertTrue(res["protocol_uncommitted_changes"] in (True, False)); self.assertEqual(res["sample_flow"]["posts_built"], 88)
        self.assertEqual(res["sample_flow"]["posts_with_swap"], 80); self.assertEqual(res["adjudication"]["cells_disagreeing"], len(adj))
        self.assertEqual(set(res["analysis_primary_rep"]), {"primary", "valid_only"}); self.assertEqual(len(res["analysis_primary_rep"]["primary"]), 6)
        self.assertIn("overall", res["decision"]); self.assertIn("## Decision", md)
        blob = json.dumps(res) + md                                              # no row id and no per-post id may appear in the outputs
        self.assertFalse(any(k[0] in blob for k in key))
        # a missing adjudication must stop the run, never be guessed
        rows.pop(next(iter(rows))); write_csv(os.path.join(d, "adj2.csv"), ["row_id", *A.QS], rows.values(), dict_rows=True)
        with self.assertRaises(SystemExit): A.main(["--rater1", d + "/r1.json", "--rater2", d + "/r2.json", "--adjudication", d + "/adj2.csv", "--key", kp, "--out-dir", d, "--allow-dirty-protocol"])


if __name__ == "__main__":
    unittest.main()
