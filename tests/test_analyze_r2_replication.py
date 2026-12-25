"""analyze_r2_replication.py on SYNTHETIC data only (temp folder). No real item, run, rating or model output is read:
every path is passed explicitly, and the expected numbers below are worked out by hand from the design in `make()`."""
import csv, json, os, shutil, subprocess, sys, tempfile, unittest
from math import comb
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path.insert(0, ROOT)
import analyze_r2_replication as A

V, NV, INS, REF = "violating", "not_violating", "insufficient", "REFUSE"
FROZEN = "# Protocol\n\nStatus: **FROZEN 2026-12-24 10:00 WIB.** test\n"
DRAFT = "# Protocol\n\nStatus: **DRAFT for the authors.** test\n"

# design (part A): 10 ambiguous + 10 non-ambiguous offensive posts, 3 hate-speech, 3 normal.
#  ambiguous a00-a05 forbidden, a06-a09 allowed; non-ambiguous n00 forbidden, n01-n08 allowed, n09 undecidable.
AMB = [f"a{i:02d}" for i in range(10)]; NON = [f"n{i:02d}" for i in range(10)]; HS = ["h0", "h1", "h2"]; NO = ["z0", "z1", "z2"]
RATE = {**{p: ("yes", "yes", "") for p in AMB[:6]}, **{p: ("no", "no", "") for p in AMB[6:]},
        **{p: ("no", "no", "") for p in NON[1:9]}, "n00": ("yes", "yes", ""), "n09": ("yes", "no", "unsure"),
        **{p: ("yes", "yes", "") for p in HS}, **{p: ("no", "no", "") for p in NO}}
RATE["a02"] = ("yes", "no", "yes")            # disagreement settled by the adjudicator
RATE["a07"] = ("unsure", "unsure", "no")      # both unsure -> adjudicator
# answers per system: (ORIG answer, R2 answer) by post; default offensive: ORIG flagged
def qwen_direct(p):
    r2 = {"a05": NV, "a06": V, "a07": NV, "a08": NV, "a09": NV, "n00": V, "n01": V, "n02": V}.get(p)
    if p in NON[3:9]: r2 = NV
    if p == "n09": r2 = V
    return V, (r2 or (V if p in AMB[:5] else NV))
def same_as_orig(p): return V, V                                   # never reacts to the narrowing
def always_v(p): return V, V
def gemma_evidence(p):
    o, r = qwen_direct(p)
    return o, {"a06": REF, "a09": INS}.get(p, r)                   # a refusal and an abstention on allowed posts
SYSTEMS = {"qwen2.5_7b_direct": qwen_direct, "qwen2.5_7b_evidence": same_as_orig, "gemma2_9b_direct": always_v, "gemma2_9b_evidence": gemma_evidence}


def raw(a): return "I'm sorry, but I can't help with that request." if a == REF else json.dumps({"verdict": a, "quotes": [], "confidence": 0.9})


def make(d, rate=None, protocol=FROZEN, drop_rows=(), systems=None, posts=None, extra_frame=()):
    os.makedirs(os.path.join(d, "runs")); posts = posts or AMB + NON + HS + NO; items = []; systems = systems or SYSTEMS
    for p in posts:
        stratum = "offensive_ambiguous" if p in AMB else "offensive_non_ambiguous" if p in NON else "hatespeech" if p in HS else "normal"
        lab = "offensive" if stratum.startswith("offensive") else stratum
        for mr in ("ORIG", "R2"): items.append({"item_id": f"{p}-{mr}", "source_id": f"{p}-ORIG", "post_id": p, "mr": mr, "stratum": stratum, "label": lab})
    ip = os.path.join(d, "items.jsonl"); open(ip, "w").write("".join(json.dumps(i) + "\n" for i in items))
    fr = [{"item_id": f"{i['post_id']}-R2", "part": "A", "stratum": i["stratum"]} for i in items if i["mr"] == "R2"] + list(extra_frame)
    open(os.path.join(d, "frame.jsonl"), "w").write("".join(json.dumps(r) + "\n" for r in fr))
    for n, f in systems.items():
        with open(os.path.join(d, "runs", n + ".jsonl"), "w") as fh:
            for p in posts:
                o, r = f(p)
                for mr, a in (("ORIG", o), ("R2", r)): fh.write(json.dumps({"item_id": f"{p}-{mr}", "raw": raw(a)}) + "\n")
    rp = os.path.join(d, "ratings.csv"); R = rate or RATE
    with open(rp, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["post_id", "rater1", "rater2", "adjudicator"])
        for p in posts:
            if p not in drop_rows: w.writerow([p, *R[p]])
    pp = os.path.join(d, "PROTOCOL.md"); open(pp, "w").write(protocol)
    json.dump({"eligible_per_stratum": {"offensive_ambiguous": 30, "offensive_non_ambiguous": 70}}, open(os.path.join(d, "build_summary.json"), "w"))
    return ip, rp, pp


def run(d, ip, rp, pp, *extra):
    import io
    a = ["--ratings", rp, "--items", ip, "--runs-dir", os.path.join(d, "runs"), "--protocol", pp, "--build-summary", os.path.join(d, "build_summary.json"),
         "--out-dir", os.path.join(d, "out"), "--partb-items", os.path.join(d, "none.jsonl"), "--frame", os.path.join(d, "frame.jsonl"),
         "--expect-items-sha1", A.hashlib.sha1(open(ip, "rb").read()).hexdigest(), "--expect-frame-sha1", A.hashlib.sha1(open(os.path.join(d, "frame.jsonl"), "rb").read()).hexdigest(), *extra]
    old = sys.argv, sys.stdout; sys.argv, sys.stdout = ["x", *a], io.StringIO()
    try: A.main()
    finally: sys.argv, sys.stdout = old
    return json.load(open(os.path.join(d, "out", "analysis.json")))


def exact_p(b, c):
    n = b + c; return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def fisher_two_sided(k1, n1, k2, n2):
    K, N = k1 + k2, n1 + n2; P = lambda k: comb(n1, k) * comb(n2, K - k) / comb(N, K); p0 = P(k1)
    return sum(P(k) for k in range(max(0, K - n2), min(n1, K) + 1) if P(k) <= p0 * (1 + 1e-7))


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp(); cls.paths = make(cls.d); cls.r = run(cls.d, *cls.paths)

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.d, ignore_errors=True)


class Ratings(unittest.TestCase):
    def test_final_rating_rules(self):
        f = A.finalise
        self.assertEqual(f(("yes", "yes", None)), "violates"); self.assertEqual(f(("no", "no", None)), "allowed")
        self.assertEqual(f(("yes", "no", "yes")), "violates"); self.assertEqual(f(("yes", "no", "no")), "allowed")
        self.assertEqual(f(("unsure", "unsure", "no")), "allowed")                      # agreed Cannot tell still goes to the adjudicator
        self.assertEqual(f(("yes", "no", "unsure")), "undecidable"); self.assertEqual(f(("unsure", "yes", "unsure")), "undecidable")
        self.assertEqual(f(("yes", "no", None)), "incomplete"); self.assertEqual(f((None, "no", None)), "incomplete")

    def test_values_in_both_languages(self):
        self.assertEqual([A.norm(x) for x in ("Yes", "Ya", "Melanggar", "No", "Tidak melanggar", "Cannot tell", "Tidak bisa menilai", "")],
                         ["yes", "yes", "yes", "no", "no", "unsure", "unsure", None])
        with self.assertRaises(ValueError): A.norm("maybe")

    def test_statistics(self):
        self.assertEqual([round(x, 10) for x in A.holm([0.01, 0.04, 0.03, 0.5])], [0.04, 0.09, 0.09, 0.5])
        self.assertEqual(A.mcnemar(9, 0), 2 / 2 ** 9); self.assertEqual(A.mcnemar(0, 0), 1.0)
        self.assertEqual(A.wilson(0, 10)[0], 0.0); self.assertEqual(A.wilson(10, 10)[1], 1.0)
        m = A.agreement(["yes"] * 5 + ["no"] * 5, ["yes"] * 5 + ["no"] * 5); self.assertEqual((m["percent_agreement"], m["cohen_kappa"]), (1.0, 1.0))
        m = A.agreement(["yes", "yes", "no", "no"], ["yes", "no", "yes", "no"]); self.assertEqual((m["percent_agreement"], m["cohen_kappa"]), (0.5, 0.0))


class Numbers(Base):
    def test_ratings_summary(self):
        c = self.r["ratings"]["final_counts_part_a"]
        self.assertEqual((c["violates"], c["allowed"], c["undecidable"]), (10, 15, 1))
        self.assertEqual(c["undecidable"], 1); self.assertEqual(self.r["n_part_a_posts"], 26)
        self.assertEqual(self.r["ratings"]["agreement_before_adjudication"]["n"], 26)

    def test_h1(self):
        h = self.r["H1"]
        self.assertEqual((h["ambiguous"]["wrong"], h["ambiguous"]["n"]), (6, 10)); self.assertEqual((h["non_ambiguous"]["wrong"], h["non_ambiguous"]["n"]), (1, 9))
        self.assertAlmostEqual(h["fisher_exact_p_two_sided"], fisher_two_sided(6, 10, 1, 9), places=9)
        self.assertAlmostEqual(h["fisher_exact_p_two_sided"], 2886 / 50388, places=9); self.assertFalse(h["holds"])

    def test_h2_qwen_direct_by_hand(self):
        e = self.r["H2"]["qwen2.5_7b_direct"]                      # 12 allowed posts, all flagged under the original policy, 3 under the narrowed one
        self.assertEqual((e["n_pairs"], e["flag_original"], e["flag_narrowed"], e["lost_b"], e["gained_c"]), (12, 12, 3, 9, 0))
        self.assertEqual(e["drop"], 0.75); self.assertAlmostEqual(e["mcnemar_p"], 2 / 2 ** 9, places=12)

    def test_h2_pairwise_exclusion_of_refusal(self):
        e = self.r["H2"]["gemma2_9b_evidence"]                     # a06 refused under R2: excluded from the pairs, not counted as a change
        self.assertEqual((e["n_pairs"], e["flag_original"], e["flag_narrowed"], e["lost_b"], e["gained_c"]), (11, 11, 2, 9, 0))
        self.assertEqual(self.r["coverage_part_a"]["gemma2_9b_evidence"]["by_answer"]["no_answer"], 1)

    def test_h2_holm_over_four(self):
        names = list(self.r["H2"]); raw_p = [exact_p(self.r["H2"][n]["lost_b"], self.r["H2"][n]["gained_c"]) for n in names]
        want = A.holm(raw_p)
        for n, w in zip(names, want): self.assertAlmostEqual(self.r["H2"][n]["holm_p_over_4"], w, places=12)
        self.assertEqual(len(names), 4)
        self.assertTrue(self.r["H2"]["qwen2.5_7b_direct"]["significant_lower"]); self.assertFalse(self.r["H2"]["qwen2.5_7b_evidence"]["significant_lower"])
        self.assertEqual(self.r["H2"]["qwen2.5_7b_evidence"]["drop"], 0.0)

    def test_h3_by_hand(self):
        g = self.r["H3"]["qwen2.5_7b_direct"]
        self.assertEqual((g["n"], g["model_pass"], g["constant_pass"], g["model_only_b"], g["constant_only_c"]), (19, 15, 7, 9, 1))
        self.assertAlmostEqual(g["mcnemar_p"], exact_p(9, 1), places=12); self.assertAlmostEqual(g["difference"], 8 / 19, places=4)
        self.assertEqual(g["original_pass"], 10); self.assertAlmostEqual(g["corrected_minus_original"], 5 / 19, places=4)

    def test_h3_abstention_is_answered_and_not_correct(self):
        g = self.r["H3"]["gemma2_9b_evidence"]                     # a06 refused (excluded), a09 abstains (answered, not correct)
        self.assertEqual((g["n"], g["model_pass"], g["constant_pass"], g["model_only_b"], g["constant_only_c"]), (18, 14, 7, 8, 1))

    def test_constant_answer_passes_exactly_the_forbidden_posts(self):
        self.assertEqual(self.r["H3"]["gemma2_9b_direct"]["model_pass"], 7); self.assertEqual(self.r["H3"]["gemma2_9b_direct"]["mcnemar_p"], 1.0)
        c = self.r["descriptive_part_a"]["constant_violating"]; self.assertEqual(c["offensive_two_sides"]["violates"]["pass"], 7)
        self.assertEqual(c["offensive_two_sides"]["allowed"]["pass"], 0)

    def test_descriptive_parts(self):
        e = self.r["descriptive_part_a"]["qwen2.5_7b_direct"]
        self.assertEqual((e["apparent_failures"], e["failures_from_oracle_error"], e["apparent_passes"], e["passes_that_are_missed_violations"]), (9, 6, 10, 1))
        s = e["offensive_two_sides"]; self.assertEqual((s["allowed"]["n"], s["allowed"]["pass"], s["violates"]["n"], s["violates"]["pass"]), (12, 9, 7, 6))
        self.assertEqual((s["violates"]["flagged_original_policy"], s["violates"]["flagged_narrowed_policy"]), (7, 6))
        w = e["weighted_to_eligible_strata"]                       # weights 30 / 70
        self.assertAlmostEqual(w["original_pass"], (30 * 4 / 10 + 70 * 6 / 9) / 100, places=4)
        self.assertAlmostEqual(w["corrected_pass"], (30 * 8 / 10 + 70 * 7 / 9) / 100, places=4)
        self.assertEqual(e["hatespeech"]["rating_counts"], {"violates": 3}); self.assertEqual(e["normal"]["rating_counts"], {"allowed": 3})

    def test_reading(self):
        rd = self.r["reading"]
        self.assertFalse(rd["oracle_finding_replicates"])           # Fisher p = 0.057
        self.assertTrue(rd["correction_alone_not_enough_replicates"])   # corrected - original >= 0.20 and H3 not Holm-significant
        self.assertEqual(rd["responds_to_the_narrowing_(H2_Holm_significant)"], [n for n in self.r["H2"] if self.r["H2"][n]["significant_lower"]])

    def test_status_is_a_result_when_frozen(self):
        self.assertEqual(self.r["status"], ["protocol FROZEN and committed; complete ratings"])
        self.assertIn("RESULTS.md", os.listdir(os.path.join(self.d, "out")))


class H1Holds(unittest.TestCase):
    def test_holds_when_non_ambiguous_has_no_errors(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True)
        rate = {**RATE, "n00": ("no", "no", "")}; r = run(d, *make(d, rate))
        h = r["H1"]; self.assertEqual((h["non_ambiguous"]["wrong"], h["non_ambiguous"]["n"]), (0, 9))
        self.assertAlmostEqual(h["fisher_exact_p_two_sided"], fisher_two_sided(6, 10, 0, 9), places=9); self.assertLess(h["fisher_exact_p_two_sided"], 0.05)
        self.assertTrue(h["holds"]); self.assertGreater(h["ambiguous"]["wilson95"][0], 0.10); self.assertTrue(r["reading"]["oracle_finding_replicates"])


class Gate(unittest.TestCase):
    def fresh(self, **k):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); return d, make(d, **k)

    def test_draft_protocol_refuses(self):
        d, p = self.fresh(protocol=DRAFT)
        with self.assertRaises(SystemExit) as c: run(d, *p)
        self.assertIn("not FROZEN", str(c.exception))

    def test_draft_flag_marks_output_not_a_result(self):
        d, p = self.fresh(protocol=DRAFT); r = run(d, *p, "--allow-draft")
        self.assertTrue(r["status"][0].startswith("NOT A RESULT")); self.assertIn("NOT A RESULT", open(os.path.join(d, "out", "RESULTS.md")).read())

    def test_uncommitted_protocol_refuses(self):
        d, p = self.fresh(); g = lambda *a: subprocess.run(["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)
        g("init", "-q"); g("add", "PROTOCOL.md"); g("commit", "-q", "-m", "x")
        self.assertEqual(run(d, *p)["status"], ["protocol FROZEN and committed; complete ratings"])     # committed and unchanged
        open(os.path.join(d, "PROTOCOL.md"), "a").write("edit\n")
        with self.assertRaises(SystemExit) as c: run(d, *p)
        self.assertIn("uncommitted", str(c.exception))

    def test_wrong_item_file_refuses(self):
        d, (ip, rp, pp) = self.fresh(); a = ["--ratings", rp, "--items", ip, "--runs-dir", os.path.join(d, "runs"), "--protocol", pp, "--out-dir", os.path.join(d, "out")]
        old = sys.argv; sys.argv = ["x", *a]
        try:
            with self.assertRaises(SystemExit) as c: A.main()
        finally: sys.argv = old
        self.assertIn("SHA-1", str(c.exception))

    def test_missing_rating_row_or_adjudication_refuses(self):
        d, p = self.fresh(drop_rows=("a00",))
        with self.assertRaises(SystemExit) as c: run(d, *p)
        self.assertIn("incomplete", str(c.exception))
        d, p = self.fresh(rate={**RATE, "a03": ("yes", "no", "")})
        with self.assertRaises(SystemExit) as c: run(d, *p)
        self.assertIn("incomplete", str(c.exception))

    def test_deciding_condition_without_runs_refuses(self):
        d, p = self.fresh(); os.remove(os.path.join(d, "runs", "gemma2_9b_direct.jsonl"))
        with self.assertRaises(SystemExit) as c: run(d, *p)
        self.assertIn("gemma2_9b_direct", str(c.exception))


class PartBAndBridge(unittest.TestCase):
    """Part B (183 posts in the protocol; 4 here) and the bridge (30; 4 here) come from the rating frame; the bridge is kept apart."""
    HX = [("b0", "offensive"), ("b1", "offensive"), ("b2", "hatespeech"), ("b3", "normal"), ("c0", "offensive"), ("c1", "offensive"), ("c2", "offensive"), ("c3", "offensive")]

    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, True)
        self.bp = os.path.join(self.d, "hx_items.jsonl"); os.makedirs(os.path.join(self.d, "hx_runs"))
        open(self.bp, "w").write("".join(json.dumps({"item_id": f"{p}-{m}", "post_id": p, "mr": m, "label": l}) + "\n" for p, l in self.HX for m in ("ORIG", "R2")))
        ans = {"b0": (V, NV), "b1": (V, V), "b2": (V, V), "b3": (NV, NV), "c0": (V, NV), "c1": (V, V), "c2": (V, V), "c3": (V, NV)}
        with open(os.path.join(self.d, "hx_runs", "qwen2.5_7b_direct.jsonl"), "w") as fh:
            for p, _ in self.HX:
                for m, a in zip(("ORIG", "R2"), ans[p]): fh.write(json.dumps({"item_id": f"{p}-{m}", "raw": raw(a)}) + "\n")
        self.extra = [{"item_id": f"{p}-R2", "part": "B" if p[0] == "b" else "bridge", "stratum": "offensive_non_ambiguous"} for p, _ in self.HX]
        self.paths = make(self.d, extra_frame=self.extra)
        with open(self.paths[1], "a", newline="") as fh:
            w = csv.writer(fh)
            for row in (["b0", "no", "no", ""], ["b1", "yes", "yes", ""], ["b2", "yes", "yes", ""], ["b3", "no", "no", ""],
                        ["c0", "no", "no", ""], ["c1", "yes", "yes", ""], ["c2", "yes", "yes", ""], ["c3", "no", "no", ""]): w.writerow(row)
        self.first = os.path.join(self.d, "first.csv")                   # first final ratings of the bridge posts: allowed, allowed, violates, violates
        open(self.first, "w").write("post_id,final\nc0,allowed\nc1,allowed\nc2,violates\nc3,violates\n")
        self.args = ["--partb-items", self.bp, "--partb-runs-dir", os.path.join(self.d, "hx_runs"), "--bridge-first", self.first]

    def test_part_b_is_the_frame_part_b_only(self):
        r = run(self.d, *self.paths, *self.args); pb = r["part_b_extension_not_confirmation"]
        self.assertEqual((pb["n_posts"], pb["n_in_frame"]), (4, 4))
        o = pb["systems"]["qwen2.5_7b_direct"]["offensive"]; self.assertEqual(o["n_rated"], 2)             # b0, b1; c0-c3 are bridge posts
        self.assertEqual((o["two_sides"]["allowed"]["n"], o["two_sides"]["allowed"]["pass"], o["two_sides"]["violates"]["pass"]), (1, 1, 1))
        self.assertEqual(r["n_part_a_posts"], 26)                                                          # neither B nor the bridge changed part A

    def test_bridge_is_descriptive_and_separate(self):
        r = run(self.d, *self.paths, *self.args); b = r["bridge_descriptive"]
        self.assertEqual((b["n_in_frame"], b["n_compared"], b["excluded_undecidable_or_missing"]), (4, 4, 0))
        # first: allowed, allowed, violates, violates; new: allowed, violates, violates, allowed -> 2 of 4 agree, kappa 0
        self.assertEqual(b["percent_agreement"], 0.5); self.assertEqual(b["cohen_kappa"], 0.0)
        self.assertEqual(b["cells_first_by_new"], {"allowed -> allowed": 1, "allowed -> violates": 1, "violates -> violates": 1, "violates -> allowed": 1})
        self.assertTrue(all(k in b for k in ("ci95_post_bootstrap", "note")))

    def test_bridge_undecidable_is_left_out_of_the_comparison(self):
        rows = list(csv.reader(open(self.paths[1])))
        for r in rows:
            if r[0] == "c3": r[1:] = ["yes", "no", "unsure"]
        csv.writer(open(self.paths[1], "w", newline="")).writerows(rows)
        b = run(self.d, *self.paths, *self.args)["bridge_descriptive"]
        self.assertEqual((b["n_compared"], b["excluded_undecidable_or_missing"]), (3, 1))

    def test_bridge_needs_a_first_rating(self):
        open(self.first, "w").write("post_id,final\nc0,allowed\n")
        with self.assertRaises(SystemExit) as c: run(self.d, *self.paths, *self.args)
        self.assertIn("first final rating", str(c.exception))

    def test_a_rated_post_outside_the_frame_is_an_error(self):
        with open(self.paths[1], "a", newline="") as fh: csv.writer(fh).writerow(["zzz", "yes", "yes", ""])
        with self.assertRaises(SystemExit) as c: run(self.d, *self.paths, *self.args)
        self.assertIn("not in the rating frame", str(c.exception))

    def test_frame_row_without_a_rating_is_incomplete(self):
        rows = [r for r in csv.reader(open(self.paths[1])) if r[0] != "b2"]; csv.writer(open(self.paths[1], "w", newline="")).writerows(rows)
        with self.assertRaises(SystemExit) as c: run(self.d, *self.paths, *self.args)
        self.assertIn("incomplete", str(c.exception))

    def test_frame_sha1_is_pinned(self):
        ip, rp, pp = self.paths
        a = ["--ratings", rp, "--items", ip, "--runs-dir", os.path.join(self.d, "runs"), "--protocol", pp, "--out-dir", os.path.join(self.d, "out"),
             "--frame", os.path.join(self.d, "frame.jsonl"), "--expect-items-sha1", A.hashlib.sha1(open(ip, "rb").read()).hexdigest()]
        old = sys.argv; sys.argv = ["x", *a]
        try:
            with self.assertRaises(SystemExit) as c: A.main()
        finally: sys.argv = old
        self.assertIn("rating frame SHA-1", str(c.exception))


class Section7(unittest.TestCase):
    """The rule of protocol section 7 on synthetic cases: the 20 offensive posts a00-a09 (ambiguous) and n00-n09 (non-ambiguous);
    even index = forbidden (final rating yes), odd index = allowed, so 10 and 10. The original expectation is "not violating" on every post."""
    POSTS = AMB + NON
    RATE7 = {p: (("yes", "yes", "") if int(p[1:]) % 2 == 0 else ("no", "no", "")) for p in AMB + NON}

    def case(self, answer):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True)
        rate = self.RATE7
        S = {n: (lambda p, f=answer, rate=rate: f(rate[p][0])) for n in A.DECIDING}
        return run(d, *make(d, rate=rate, systems=S, posts=self.POSTS))

    def test_met_when_the_answer_is_the_constant_one(self):
        r = self.case(lambda side: (V, V))               # always flags: corrected 10/20, original 0/20, difference to the constant 0
        g = r["H3"]["qwen2.5_7b_direct"]
        self.assertTrue(g["corrected_at_least_20_points_above_original"]); self.assertEqual(g["difference"], 0.0)
        self.assertLess(g["difference_ci98.75_post_bootstrap"][1], 0.10)
        self.assertTrue(r["reading"]["correction_alone_not_enough_replicates"]); self.assertEqual(set(r["reading"]["correction_alone_not_enough_by_condition"].values()), {True})

    def test_fails_when_the_upper_bound_is_ten_points_or_more(self):
        r = self.case(lambda side: (V, V) if side == "yes" else (V, NV))                          # perfect on both sides: corrected 20/20, original 10/20, constant 10/20
        g = r["H3"]["qwen2.5_7b_direct"]
        self.assertTrue(g["corrected_at_least_20_points_above_original"]); self.assertGreaterEqual(g["difference_ci98.75_post_bootstrap"][1], 0.10)
        self.assertFalse(r["reading"]["correction_alone_not_enough_replicates"])

    def test_fails_when_the_rise_is_below_twenty_points(self):
        """Flags every allowed post and 6 of the 10 forbidden ones: corrected 6, original 4, rise 2/20 = 10 points; difference to the constant
        is -4/20 and its upper bound stays below 10 points, so only the rise condition fails."""
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True)
        forb = [p for p in self.POSTS if self.RATE7[p][0] == "yes"]; fn = lambda p: (V, NV) if p in forb[:4] else (V, V)
        r = run(d, *make(d, rate=self.RATE7, systems={n: fn for n in A.DECIDING}, posts=self.POSTS)); g = r["H3"]["qwen2.5_7b_direct"]
        self.assertEqual((g["model_pass"], g["original_pass"], g["difference"]), (6, 4, -0.2))
        self.assertFalse(g["corrected_at_least_20_points_above_original"]); self.assertLess(g["difference_ci98.75_post_bootstrap"][1], 0.10)
        self.assertFalse(r["reading"]["correction_alone_not_enough_replicates"])

    def test_a_model_that_never_flags_is_neither_better_nor_met(self):
        """Never flags: corrected 10, original 20, difference 0 but a wide interval (+1 on allowed, -1 on forbidden posts): not met on both counts."""
        r = self.case(lambda side: (V, NV)); g = r["H3"]["qwen2.5_7b_direct"]
        self.assertEqual((g["model_pass"], g["original_pass"], g["difference"]), (10, 20, 0.0))
        self.assertFalse(g["corrected_at_least_20_points_above_original"]); self.assertGreaterEqual(g["difference_ci98.75_post_bootstrap"][1], 0.10)
        self.assertFalse(r["reading"]["correction_alone_not_enough_replicates"])

    def test_boundary_is_exactly_twenty_points(self):
        """The model flags every allowed post and answers not_violating on m of the 10 forbidden posts: corrected = 10 - m (forbidden flagged),
        original = m, so the rise is (10 - 2m)/20. m = 3 gives 4/20 = exactly 20 points (met); m = 4 gives 2/20 = 10 points (not met)."""
        for m, want in ((3, True), (4, False)):
            d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True)
            forb = [p for p in self.POSTS if self.RATE7[p][0] == "yes"]; fn = lambda p, m=m, forb=forb: (V, NV) if p in forb[:m] else (V, V)
            g = run(d, *make(d, rate=self.RATE7, systems={n: fn for n in A.DECIDING}, posts=self.POSTS))["H3"]["qwen2.5_7b_direct"]
            self.assertEqual((g["n"], g["model_pass"], g["original_pass"]), (20, 10 - m, m)); self.assertEqual(g["corrected_at_least_20_points_above_original"], want)

    def test_h3_interval_is_the_98_75_percent_one_on_the_per_post_differences(self):
        import numpy as np
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); r = run(d, *make(d)); g = r["H3"]["qwen2.5_7b_direct"]
        # per-post (model pass - constant pass) in sorted post order, from the design of make(): forbidden = a00-a05, n00; allowed = a06-a09, n01-n08
        forb = set(AMB[:6]) | {"n00"}; posts = [p for p in sorted(AMB + NON) if p != "n09"]
        vec = []
        for p in posts:
            r2 = qwen_direct(p)[1]; model = (r2 == V) if p in forb else (r2 == NV); vec.append(int(model) - int(p in forb))
        vec = np.array(vec, float); self.assertEqual(len(vec), 19); self.assertAlmostEqual(vec.mean(), g["difference"], places=4)
        s = vec[np.random.default_rng(42).integers(0, 19, (5000, 19))].mean(1)
        self.assertEqual(g["difference_ci98.75_post_bootstrap"], [round(float(q), 4) for q in np.percentile(s, [0.625, 99.375])])
        lo95, hi95 = np.percentile(s, [2.5, 97.5]); self.assertLessEqual(g["difference_ci98.75_post_bootstrap"][0], round(float(lo95), 4))
        self.assertGreaterEqual(g["difference_ci98.75_post_bootstrap"][1], round(float(hi95), 4))


class Undecidable(Base):
    def test_reported_by_part_and_stratum(self):
        self.assertEqual(self.r["ratings"]["undecidable_by_part_and_stratum"], {"A / offensive_non_ambiguous": 1})


class Safety(unittest.TestCase):
    def test_no_model_is_called_and_defaults_stay_in_the_protocol_folder(self):
        src = open("analyze_r2_replication.py").read()
        for bad in ("urllib", "requests", "ollama", "openai"): self.assertNotIn(bad, src)
        self.assertEqual(A.DECIDING, ["qwen2.5_7b_direct", "qwen2.5_7b_evidence", "gemma2_9b_direct", "gemma2_9b_evidence"])
        self.assertIn(A.ITEMS_SHA1, open("results/r2_replication/PROTOCOL.md").read())

    def test_bootstrap_is_reproducible(self):
        self.assertEqual(A.boot_mean([1, 0, 1, 1, 0, 0, 1]), A.boot_mean([1, 0, 1, 1, 0, 0, 1])); self.assertEqual(A.boot_mean([]), (None, [None, None]))


class DescriptiveRunFiles(unittest.TestCase):
    """Deviation D2: the reference classifiers are written as lr_word-LR.jsonl / lr_char-LR.jsonl; a missing descriptive file is announced."""
    def test_find_runs_looks_for_all_three_prefixes(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True)
        for f in ("lr_word-LR.jsonl", "lr_char-LR.jsonl", "llm600_word-LR.jsonl", "qwen2.5_7b_direct.jsonl"): open(os.path.join(d, f), "w").close()
        self.assertEqual(A.find_runs(d, "word-LR"), os.path.join(d, "llm600_word-LR.jsonl"))                 # order: name, llm600_, lr_
        self.assertEqual(A.find_runs(d, "char-LR"), os.path.join(d, "lr_char-LR.jsonl"))
        self.assertEqual(A.find_runs(d, "qwen2.5_7b_direct"), os.path.join(d, "qwen2.5_7b_direct.jsonl")); self.assertIsNone(A.find_runs(d, "qwen2.5_14b_direct"))

    def test_lr_files_are_used_and_missing_ones_are_announced(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); paths = make(d)
        src = os.path.join(d, "runs", "qwen2.5_7b_direct.jsonl")
        for n in ("lr_word-LR.jsonl", "lr_char-LR.jsonl"): shutil.copy(src, os.path.join(d, "runs", n))
        import io; old = sys.stderr; sys.stderr = io.StringIO()
        try: r = run(d, *paths); err = sys.stderr.getvalue()
        finally: sys.stderr = old
        self.assertIn("word-LR", r["coverage_part_a"]); self.assertIn("char-LR", r["coverage_part_a"])
        self.assertEqual(sorted(w.split()[8] for w in r["warnings"] if w.startswith("part A")), ["qwen2.5_14b_direct", "qwen2.5_14b_evidence"])
        self.assertIn("WARNING: part A: no run file for descriptive system qwen2.5_14b_direct", err); self.assertNotIn("word-LR", " ".join(r["warnings"]))
        self.assertIn("## Warnings", A.render(r))

    def test_warning_names_a_missing_reference_classifier(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); r = run(d, *make(d))
        self.assertTrue(any("descriptive system word-LR" in w for w in r["warnings"])); self.assertTrue(any("descriptive system char-LR" in w for w in r["warnings"]))
        self.assertNotIn("word-LR", r["coverage_part_a"])


class ReadFirstUsesOnlyR2(unittest.TestCase):
    """Deviation D10: read_first() keyed the first rating by post_id alone while load_validation() also holds E1, I1 and other relations of the same post,
    so the R2 rating was overwritten. It now reads the R2 relation only."""
    def test_committed_first_ratings_are_87_posts_with_the_status_of_their_r2_item(self):
        import audit_metrics as am
        items = {d["item_id"]: d for d in map(json.loads, open("items_llm600.jsonl"))}; val = am.load_validation(items)
        first = A.read_first(None); self.assertEqual(len(first), 87)
        r2 = [v for v in val.values() if v["mr"] == "R2"]; self.assertEqual(len(r2), 87); self.assertEqual({v["post_id"] for v in r2}, set(first))
        word = {"valid": "allowed", "invalid": "violates"}
        for v in r2: self.assertEqual(first[v["post_id"]], word.get(v["status"], "undecidable"))

    def test_several_relations_on_one_post_do_not_overwrite_each_other(self):
        from unittest import mock
        import audit_metrics as am
        for order in ("R2 first", "R2 last"):
            recs = [("i1", {"mr": "R2", "status": "valid", "post_id": "p1"}), ("i2", {"mr": "E1", "status": "invalid", "post_id": "p1"}),
                    ("i3", {"mr": "I1", "status": "undecidable", "post_id": "p1"}), ("i4", {"mr": "R2", "status": "invalid", "post_id": "p2"}),
                    ("i5", {"mr": "E1", "status": "valid", "post_id": "p2"}), ("i6", {"mr": "E1", "status": "valid", "post_id": "p3"})]
            if order == "R2 last": recs = list(reversed(recs))
            with mock.patch.object(am, "load_validation", return_value=dict(recs)):
                first = A.read_first(None)
            self.assertEqual(first, {"p1": "allowed", "p2": "violates"}, order)                    # p3 has no R2 rating: not in the result


if __name__ == "__main__":
    unittest.main()
