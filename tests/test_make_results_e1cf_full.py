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

    def test_report_separates_the_protocol_label_from_the_reading(self):
        self.assertIn("Label fixed in the protocol", self.txt); self.assertIn("not read as a causal role of identity terms", self.txt); self.assertNotIn("**SUPPORT", self.txt)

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


def test_main_table_rounds_once(tmp_path):
    """64/265 is stored as 0.2415; it must be printed as 24.2, not 24.1 (rounding a rounded value)."""
    import subprocess, sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]; gen = root / 'paper' / 'manuscript_tables' / 'gen_counterfactual_table.py'
    subprocess.run([sys.executable, str(gen), str(root), str(tmp_path)], check=True, capture_output=True)
    new = (tmp_path / 'tab_cfmain_body.tex').read_text()
    assert '& 55.8 & 31.7 &' in new and '+24.2 [+17.7, +30.6]' in new
    valid = (tmp_path / 'tab_cfvalid_body.tex').read_text()
    assert 'Gemma 2 / evidence & 4 & 58 & 159 & +2.5 [+0.6, +5.0] & 4/0 & 0.125' in valid
    assert valid == (gen.parent / 'tables' / 'tab_cfvalid_body.tex').read_text()
    assert '+29.8 [+24.2, +35.5]; 80/1' in (gen.parent / 'tables' / 'tab_cfsub_body.tex').read_text()
    assert new == (gen.parent / 'tables' / 'tab_cfmain_body.tex').read_text()
