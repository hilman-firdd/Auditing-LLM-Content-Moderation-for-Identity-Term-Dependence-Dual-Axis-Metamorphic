"""RESULTS.md for the full split is generated, deterministic, and every H1/S1/S6 number in it comes from the JSON files."""
import json, os, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path.insert(0, ROOT)
from make_results_e1cf_full import pts, nm
D = "results/e1_counterfactual_full"

class MakeResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.o1, cls.o2 = os.path.join(cls.tmp, "a.md"), os.path.join(cls.tmp, "b.md")
        for o in (cls.o1, cls.o2):
            p = subprocess.run([sys.executable, "-I", "make_results_e1cf_full.py", "--out", o], capture_output=True, text=True)
            assert p.returncode == 0, p.stderr[-500:]
        cls.txt = open(cls.o1).read()
        cls.A = json.load(open(f"{D}/analysis.json")); cls.E = json.load(open(f"{D}/extras.json"))

    def test_deterministic(self):
        self.assertEqual(self.txt, open(self.o2).read())

    def test_decision_label_is_the_json_one(self):
        self.assertIn(self.A["decision"]["verdict"], self.txt)

    def test_h1_and_s1_numbers_present(self):
        for s, v in self.A["systems"].items():
            for k in ("H1_PLC_minus_NEU", "S1_PLCDEL_minus_DEL"):
                row = [l for l in self.txt.splitlines() if l.startswith(f"| {nm(s)} |") and f' {pts(v[k]["risk_difference"])} |' in l]
                self.assertTrue(row, (s, k))

    def test_half_up_rounding_and_table_safety(self):
        self.assertEqual(pts(0.2415), "24.2"); self.assertEqual(pts(-0.0226), "-2.3"); self.assertEqual(pts(None), "—")
        for l in self.txt.splitlines():
            if l.startswith("| qwen") or l.startswith("| gemma") or l.startswith("| llama"):
                self.assertNotIn("|direct", l); self.assertNotIn("|evidence", l)

    def test_s6_numbers_present(self):
        for s, v in self.E["S6_valid_only"].items():
            h = v["valid_only_H1"]
            self.assertTrue([l for l in self.txt.splitlines() if l.startswith(f"| {nm(s)} | {h['n_pairs']} |") and f" {pts(h['risk_difference'])} |" in l], s)

if __name__ == "__main__":
    unittest.main()
