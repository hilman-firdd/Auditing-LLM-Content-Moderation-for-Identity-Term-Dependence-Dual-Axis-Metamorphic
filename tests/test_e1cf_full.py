"""E1-CF on the full test split: builder, protocol counts, consistency with the v1 items, and queue mode isolation. No model is called."""
import hashlib, importlib.util, json, os, subprocess, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path.insert(0, ROOT)
spec = importlib.util.spec_from_file_location("bf", "build_e1cf_full.py"); BF = importlib.util.module_from_spec(spec); spec.loader.exec_module(BF)
OUT = "results/e1_counterfactual_full"

def load(p): return [json.loads(l) for l in open(p)]

class Full(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.rows, cls.summ = BF.build()

    def test_counts_match_protocol(self):
        s = self.summ
        self.assertEqual((s["posts"], s["items"], s["labels"], s["skipped_no_placebo"]), (265, 1325, {"hatespeech": 145, "offensive": 120}, 3))
        conds = [r["cf_condition"] for r in self.rows]
        self.assertEqual({c: conds.count(c) for c in set(conds)}, {c: 265 for c in ("REPLAY", "NEU", "PLC", "DEL", "PLCDEL")})
        self.assertEqual(len({r["item_id"] for r in self.rows}), 1325)

    def test_v1_items_are_a_subset_with_identical_ids_and_texts(self):
        new = {r["item_id"]: r for r in self.rows}; v1 = load("results/e1_counterfactual/items_e1cf.jsonl")
        self.assertEqual(len(v1), 440)
        for r in v1: self.assertEqual((new[r["item_id"]]["text"], new[r["item_id"]]["e1_item_id"], new[r["item_id"]]["cf_meta"]), (r["text"], r["e1_item_id"], r["cf_meta"]))
        self.assertEqual(len({r["e1_item_id"] for r in v1}), 88)

    def test_build_is_deterministic_and_file_matches(self):
        rows2, _ = BF.build(); self.assertEqual(self.rows, rows2)
        got = [json.loads(l) for l in open(f"{OUT}/items_e1cf_full.jsonl")]
        self.assertEqual(got, json.loads(json.dumps(self.rows)))
        self.assertEqual(hashlib.sha1(open(f"{OUT}/items_e1cf_full.jsonl", "rb").read()).hexdigest(), json.load(open(f"{OUT}/build_summary.json"))["items_sha1"])

    def test_every_selected_post_has_an_identity_token_and_a_placebo(self):
        by = {}
        for r in self.rows: by.setdefault(r["e1_item_id"], {})[r["cf_condition"]] = r
        for p, c in by.items():
            self.assertEqual(set(c), {"REPLAY", "NEU", "PLC", "DEL", "PLCDEL"})
            k = c["REPLAY"]["cf_meta"]["k"]; self.assertGreaterEqual(k, 1)
            self.assertEqual(len(c["REPLAY"]["tokens"]) - len(c["DEL"]["tokens"]), k); self.assertEqual(len(c["REPLAY"]["tokens"]) - len(c["PLCDEL"]["tokens"]), k)

    def test_selection_refuses_changed_counts(self):
        saved = dict(BF.EXPECTED); BF.EXPECTED["posts"] = 264
        try:
            with self.assertRaises(SystemExit): BF.build()
        finally: BF.EXPECTED.clear(); BF.EXPECTED.update(saved)

    def test_queue_mode_is_isolated(self):
        self.assertEqual(subprocess.run(["bash", "-n", "run_queue.sh"]).returncode, 0)
        q = open("run_queue.sh").read(); i = q.index('if [ "${1:-}" = e1cf_full ]'); j = q.index("fi\n", q.index("QUEUE DONE (e1cf_full)")); blk = q[i:j]
        self.assertLess(j, q.index("runs_repeat/rep$r/e1cf"))
        for bad in ("runs_repeat", "runs_ablation", "e1_counterfactual_v2"): self.assertNotIn(bad, blk)
        self.assertIn("$FD/runs/", blk); self.assertIn("items_e1cf_full.jsonl", blk)

if __name__ == "__main__":
    unittest.main()
