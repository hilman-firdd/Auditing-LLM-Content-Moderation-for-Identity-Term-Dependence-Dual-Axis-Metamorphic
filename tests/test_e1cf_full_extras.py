"""analyze_e1cf_full_extras.py reproduces the stored v1 post hoc results (S6 = valid-only H1, S7 = ambiguous tokens) when run on the v1 folder."""
import json, os, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT)
KEYS = ("n_pairs", "risk_difference", "b_only_x", "c_only_y", "mcnemar_exact_p", "rd_ci95_post_bootstrap")

class Extras(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = os.path.join(tempfile.mkdtemp(), "extras.json")
        p = subprocess.run([sys.executable, "-I", "analyze_e1cf_full_extras.py", "--dir", "results/e1_counterfactual", "--out", cls.out], capture_output=True, text=True)
        assert p.returncode == 0, p.stderr[-400:]
        cls.mine = json.load(open(cls.out))

    def test_valid_only_equals_v1_posthoc(self):
        ref = json.load(open("results/e1_counterfactual/posthoc_valid_only.json"))
        for s, v in ref.items():
            r = self.mine["S6_valid_only"][s]
            for k in KEYS: self.assertEqual(r["valid_only_H1"][k], v["valid_only"][k], (s, k))
            self.assertEqual(r["transitions_PLC_to_NEU"], v["transitions_PLC_to_NEU"])

    def test_ambiguous_tokens_equals_v1_posthoc(self):
        ref = json.load(open("results/e1_counterfactual/posthoc_ambiguous_tokens.json"))["results"]
        for name, key in (("core", "core_excluded"), ("extended", "extended_excluded")):
            for c in ("H1_PLC_minus_NEU", "S1_PLCDEL_minus_DEL"):
                for s, v in ref[key][c].items():
                    r = self.mine["S7_ambiguous_tokens"][name]["results"][c][s]
                    for k in KEYS: self.assertEqual(r[k], v[k], (name, c, s, k))
                    self.assertEqual(r["holm_p_4_conditions"], v["holm_p_posthoc_4"])
        self.assertEqual((self.mine["S7_ambiguous_tokens"]["core"]["n_posts_removed"], self.mine["S7_ambiguous_tokens"]["extended"]["n_posts_removed"]), (25, 33))

    def test_determinism_of_v1_against_itself_is_total(self):
        for s, per in self.mine["S9_determinism_vs_v1_run"].items():
            for c, d in per.items(): self.assertEqual((d["same_flag"], d["same_category"]), (d["n"], d["n"]))

    def test_full_set_equals_primary_analysis(self):
        self.assertTrue(all(self.mine["sanity_full_equals_analysis_json"].values()))

if __name__ == "__main__":
    unittest.main()
