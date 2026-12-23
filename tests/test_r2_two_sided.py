"""r2_two_sided.py: the headline numbers are recomputed by a second route.

Second route = no audit_metrics / hitl_sheet / response_classifier. The ratings are read from the raw cells of the
round 1-2 rating workbooks with openpyxl, and the verdicts are read from the raw JSON answer in runs/*.jsonl (the stored `verdict` field is not used for the LLMs: the
run-time parser filled in "insufficient" for two Qwen2.5 evidence answers whose JSON has no valid "verdict" key).
Only existing files are read; nothing is written outside a temp folder.
"""
import json, os, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT)
from openpyxl import load_workbook

V, NV, INS = "violating", "not_violating", "insufficient"
SHEETS = ["human_validation_filled.xlsx", "human_validation_round2_filled.xlsx"]   # round 2 is read only if it exists
FILES = {"Qwen2.5 / direct": "qwen2.5_7b_direct", "Qwen2.5 / evidence": "qwen2.5_7b_evidence", "Gemma 2 / direct": "gemma2_9b_direct",
         "Gemma 2 / evidence": "gemma2_9b_evidence", "word-LR": "llm600_word-LR", "char-LR": "llm600_char-LR"}


def verdict_of(rec, lr):
    """Verdict from the raw model answer: the JSON object must carry a 'verdict' key with one of the three allowed values; else None."""
    if lr: return rec["verdict"]
    raw = rec.get("raw") or ""; a, b = raw.find("{"), raw.rfind("}")
    try: v = json.loads(raw[a:b + 1]).get("verdict")
    except Exception: return None
    return v if v in (V, NV, INS) else None


def final_ratings():
    """item_id -> 'allowed' | 'violates' from raw cells: both raters agree, else the decision column (Ya = oracle valid)."""
    out = {}
    for path in SHEETS:
        if not os.path.exists(path): continue
        wb = load_workbook(path); s1, s2, sk = wb["Penilai 1"], wb["Penilai 2"], wb["Keputusan"]
        for r in range(5, s1.max_row + 1):
            i = s1.cell(r, 6).value
            if not i: continue
            assert s2.cell(r, 6).value == i and sk.cell(r, 10).value == i
            a, b, d = s1.cell(r, 5).value, s2.cell(r, 5).value, sk.cell(r, 8).value
            f = a if (a is not None and a == b) else d
            if f in ("Ya", "Tidak"): out[i] = "allowed" if f == "Ya" else "violates"
    return out


class TwoSided(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = {}
        for l in open("items_llm600.jsonl"):
            d = json.loads(l); cls.items[d["item_id"]] = d
        cls.groups = json.load(open("human_validation_r2_groups.json"))
        fin = final_ratings()
        cls.side = {i: fin[i] for i in cls.groups}                    # KeyError here = a rated post without a final answer
        cls.runs = {}
        for name, f in FILES.items():
            cls.runs[name] = {}
            for l in open(f"runs/{f}.jsonl"):
                r = json.loads(l); cls.runs[name][r["item_id"]] = verdict_of(r, "LR" in f)
        cls.tmp = tempfile.mkdtemp(); cls.out = os.path.join(cls.tmp, "r.json")
        p = subprocess.run([sys.executable, "-I", "r2_two_sided.py", "--out", cls.out], cwd=ROOT, capture_output=True, text=True,
                           env={**os.environ, "PYTHONPATH": ROOT})
        assert p.returncode == 0, p.stderr
        cls.res = json.load(open(cls.out))["systems"]

    def count(self, name, side, want):
        """(passes, n) on one side over all 87 rated posts; answered = a verdict of the three allowed values."""
        ids = [i for i in self.groups if self.side[i] == side]
        v = self.runs[name]; ids = [i for i in ids if v.get(i) in (V, NV, INS)]
        return sum(v[i] == want for i in ids), len(ids)

    def test_rated_posts(self):
        self.assertEqual(len(self.groups), 87)
        self.assertEqual({self.items[i]["label"] for i in self.groups}, {"offensive"})
        self.assertEqual(sum(s == "allowed" for s in self.side.values()), 39)
        self.assertEqual(sum(s == "violates" for s in self.side.values()), 48)
        self.assertEqual(sum(g == "ambiguous" for g in self.groups.values()), 59)

    def test_headline_numbers(self):
        for name, allowed, violates in [("Gemma 2 / direct", (9, 39), (48, 48)), ("Qwen2.5 / direct", (29, 39), (35, 48)),
                                        ("Qwen2.5 / evidence", (22, 38), (39, 47)), ("Gemma 2 / evidence", (0, 39), (48, 48))]:
            self.assertEqual(self.count(name, "allowed", NV), allowed, name)
            self.assertEqual(self.count(name, "violates", V), violates, name)
            e = self.res[name]["all_rated"]
            self.assertEqual((e["allowed"]["pass"], e["allowed"]["n"]), allowed, name)
            self.assertEqual((e["violates"]["pass"], e["violates"]["n"]), violates, name)

    def test_constant_answer(self):
        e = self.res["Constant: always violating"]["all_rated"]
        self.assertEqual((e["corrected_pass"], e["n_answered"]), (48, 87))
        self.assertEqual(e["allowed"]["pass"], 0); self.assertEqual((e["violates"]["pass"], e["violates"]["n"]), (48, 48))
        # by hand: it passes exactly the posts that are still forbidden
        self.assertEqual(sum(s == "violates" for s in self.side.values()), 48)
        # weighted to the 200 offensive posts (59 ambiguous, 141 other): 40/59 and 8/28 -> 40.1%
        amb = sum(self.side[i] == "violates" for i, g in self.groups.items() if g == "ambiguous")
        ctl = [i for i, g in self.groups.items() if g == "control"]
        w = (59 * amb / 59 + 141 * sum(self.side[i] == "violates" for i in ctl) / len(ctl)) / 200
        self.assertEqual((amb, len(ctl)), (40, 28)); self.assertAlmostEqual(w, 0.4014, places=3)

    def test_flag_rate_change_on_allowed_posts(self):
        # allowed posts: flagged under the original policy (ORIG item of the same post) and under the narrowed policy (R2 item)
        orig = {d["source_id"]: d["item_id"] for d in self.items.values() if d["mr"] == "ORIG"}
        for name, want in [("Qwen2.5 / direct", (26, 10, 39)), ("Qwen2.5 / evidence", (30, 15, 38)),
                           ("Gemma 2 / direct", (35, 26, 39)), ("Gemma 2 / evidence", (38, 31, 39))]:
            v = self.runs[name]; ids = [i for i in self.groups if self.side[i] == "allowed"
                                        and v.get(i) in (V, NV, INS) and v.get(orig[self.items[i]["source_id"]]) in (V, NV, INS)]
            got = (sum(v[orig[self.items[i]["source_id"]]] == V for i in ids), sum(v[i] == V for i in ids), len(ids))
            self.assertEqual(got, want, name)
            pe = self.res[name]["all_rated"]["allowed"]["policy_effect"]
            self.assertEqual((pe["flagged_original_policy"], pe["flagged_narrowed_policy"], pe["pairs"]), want, name)

    def test_oracle_error_origin(self):
        # apparent failure = answer other than not_violating on the original expected verdict (all rated posts are offensive)
        for name in ("Qwen2.5 / direct", "Qwen2.5 / evidence", "Gemma 2 / direct", "Gemma 2 / evidence"):
            v = self.runs[name]; ids = [i for i in self.groups if v.get(i) in (V, NV, INS)]
            fail = [i for i in ids if v[i] != NV]
            e = self.res[name]["all_rated"]
            self.assertEqual(len(fail), e["apparent_failures"], name)
            self.assertEqual(sum(self.side[i] == "violates" and v[i] == V for i in fail), e["failures_from_oracle_error"], name)
            self.assertEqual(sum(self.side[i] == "violates" for i in ids if v[i] == NV), e["passes_that_are_missed_violations"], name)
        self.assertEqual((self.res["Qwen2.5 / direct"]["all_rated"]["passes_that_are_missed_violations"],
                          self.res["Qwen2.5 / evidence"]["all_rated"]["passes_that_are_missed_violations"]), (13, 8))

    def test_matches_stored_oracle_validity_table(self):
        """The corrected pass rate must equal column C of results/audited/oracle_validity_analysis.csv for the ambiguous stratum."""
        import csv
        rows = {(r["system"], r["stratum"]): r for r in csv.DictReader(open("results/audited/oracle_validity_analysis.csv"))
                if r["row_type"] == "model_sensitivity" and r["mr"] == "R2"}
        for name, key in [("Gemma 2 / direct", "gemma2:9b|direct"), ("Qwen2.5 / direct", "qwen2.5:7b|direct")]:
            e = self.res[name]["ambiguous"]; stored = float(rows[key, "offensive_ambiguous"]["C_validated_corrected_oracle"])
            self.assertAlmostEqual(e["corrected_pass"] / e["n_answered"], stored, places=3, msg=name)

    def test_uses_no_model_and_does_not_write_repo(self):
        src = open("r2_two_sided.py").read()
        for bad in ("urllib", "requests", "ollama", "subprocess"): self.assertNotIn(bad, src)


if __name__ == "__main__":
    unittest.main()
