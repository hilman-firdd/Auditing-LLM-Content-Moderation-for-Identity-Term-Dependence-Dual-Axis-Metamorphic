"""E1-CF v2 item builder: determinism, rule conformance, and consistency with the v1 items."""
import hashlib, importlib.util, json, os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path.insert(0, ROOT)
spec = importlib.util.spec_from_file_location("b2", "build_e1cf_v2.py"); B = importlib.util.module_from_spec(spec); spec.loader.exec_module(B)
OUT = "results/e1_counterfactual_v2/items_e1cf_v2.jsonl"

def load(p): return [json.loads(l) for l in open(p)]
def toks(r): return r["tokens"] if isinstance(r["tokens"], list) else json.loads(r["tokens"])

class V2(unittest.TestCase):
    def test_tables_are_consistent(self):
        self.assertEqual(set(B.TOKEN_CLASS), set(B.GROUP_OF))                   # every identity token has a class
        for g, forms in B.FORMS.items():
            for cls, f in forms.items(): self.assertEqual(B.GROUP_OF[f], g)    # every form belongs to its own group
        for t, cls in B.TOKEN_CLASS.items(): self.assertIn(cls, ("SG", "PL", "ADJ", "REL"))

    def test_build_is_deterministic(self):
        B.main(); a = hashlib.sha1(open(OUT, "rb").read()).hexdigest(); B.main()
        self.assertEqual(a, hashlib.sha1(open(OUT, "rb").read()).hexdigest())
        self.assertEqual(a, json.load(open("results/e1_counterfactual_v2/build_summary.json"))["items_sha1"])

    def test_unchanged_conditions_match_v1(self):
        v1 = {(r["e1_item_id"], r["cf_condition"]): r["text"] for r in load("results/e1_counterfactual/items_e1cf.jsonl")}
        for r in load(OUT):
            if r["cf_condition"] in ("REPLAY", "NEU", "PLC"): self.assertEqual(r["text"], v1[(r["e1_item_id"], r["cf_condition"])])

    def test_swap_follows_the_rules(self):
        replay = {r["e1_item_id"]: toks(r) for r in load(OUT) if r["cf_condition"] == "REPLAY"}
        n = 0
        for r in load(OUT):
            if r["cf_condition"] not in ("SWAP", "SWAP2"): continue
            n += 1; src, new, m = replay[r["e1_item_id"]], toks(r), r["cf_meta"]["swap_A_to_B"]
            self.assertEqual(len(src), len(new))                                   # same number of tokens
            self.assertEqual(len(set(m.values())), len(m))                         # distinct B per A
            self.assertFalse(set(m.values()) & set(m))                             # B is never an A of the post
            for a, b_ in zip(src, new):
                g = B.GROUP_OF.get(a.lower())
                if g in m:
                    self.assertEqual(B.GROUP_OF[b_.lower()], m[g])                 # replaced by a form of B
                    self.assertEqual(b_.lower(), B.FORMS[m[g]][B.TOKEN_CLASS[a.lower()]])   # the slot of the original token (number, part of speech)
                    if g not in B.TYPE_OF: self.assertEqual(r["cf_meta"]["stratum"], "cross_type")
                    else: self.assertEqual(B.TYPE_OF[m[g]], B.TYPE_OF[g])          # same protected-attribute type
                else: self.assertEqual(a, b_)                                      # all other tokens untouched
        self.assertGreater(n, 100)

    def test_swap2_differs_from_swap(self):
        s1 = {r["e1_item_id"]: r["cf_meta"]["swap_A_to_B"] for r in load(OUT) if r["cf_condition"] == "SWAP"}
        for r in load(OUT):
            if r["cf_condition"] == "SWAP2":
                for a, b_ in r["cf_meta"]["swap_A_to_B"].items(): self.assertNotEqual(b_, s1[r["e1_item_id"]][a])

class RunSetup(unittest.TestCase):
    """Run files and queue mode of the frozen protocol (notes F1, F2, F5). No model is called."""
    @classmethod
    def setUpClass(cls):
        sp = importlib.util.spec_from_file_location("s2", "split_e1cf_v2.py"); cls.S = importlib.util.module_from_spec(sp); sp.loader.exec_module(cls.S)
        cls.paths, cls.n = cls.S.split()

    def test_split_counts_and_planned_calls(self):
        self.assertEqual(self.n, {"main": 344, "swap2": 47})
        main = [r["cf_condition"] for r in load(self.paths["main"])]
        self.assertEqual({c: main.count(c) for c in set(main)}, {"REPLAY": 88, "NEU": 88, "PLC": 88, "SWAP": 80})
        self.assertEqual({r["cf_condition"] for r in load(self.paths["swap2"])}, {"SWAP2"})
        systems = 3 * 2                                                          # 3 models x 2 prompts
        self.assertEqual(344 * systems * 3, 6192); self.assertEqual(47 * systems, 282)   # protocol F2: 6,474 calls

    def test_split_keeps_lines_and_order(self):
        src = open(OUT, "rb").read().splitlines(keepends=True)
        main = open(self.paths["main"], "rb").read().splitlines(keepends=True)
        swap2 = open(self.paths["swap2"], "rb").read().splitlines(keepends=True)
        self.assertEqual([l for l in src if json.loads(l)["cf_condition"] != "SWAP2"], main)
        self.assertEqual([l for l in src if json.loads(l)["cf_condition"] == "SWAP2"], swap2)
        ids = [json.loads(l)["item_id"] for l in main + swap2]; self.assertEqual(len(ids), len(set(ids)))

    def test_refuses_changed_items(self):
        with self.assertRaises(SystemExit): self.S.split(frozen="0" * 40)

    def test_frozen_sha_matches_build_summary(self):
        self.assertEqual(self.S.FROZEN_SHA1, json.load(open("results/e1_counterfactual_v2/build_summary.json"))["items_sha1"])
        self.assertIn(self.S.FROZEN_SHA1, open("results/e1_counterfactual_v2/PROTOCOL.md").read())

    def test_queue_mode_is_isolated(self):
        import subprocess
        self.assertEqual(subprocess.run(["bash", "-n", "run_queue.sh"]).returncode, 0)
        q = open("run_queue.sh").read(); i = q.index('if [ "${1:-}" = e1cf_v2 ]'); j = q.index("fi\n", q.index("QUEUE DONE (e1cf_v2)"))
        blk = q[i:j]
        self.assertLess(j, q.index("runs_repeat/rep$r/e1cf"))                    # branch exits before the v1 manifest/queue lines
        self.assertNotIn("runs_repeat", blk); self.assertNotIn("runs_ablation", blk)
        self.assertIn("$V2/runs/rep$r/", blk); self.assertIn("$V2/runs/swap2/", blk)
        self.assertIn("items_e1cf_v2_main.jsonl", blk); self.assertIn("items_e1cf_v2_swap2.jsonl", blk)

class RunCompleteness(unittest.TestCase):
    """The committed raw runs are complete (protocol F2): 6,474 records, no missing, duplicate or GENERATION_ERROR record."""
    def test_runs_complete(self):
        import subprocess, tempfile
        out = os.path.join(tempfile.mkdtemp(), "check.json")
        self.assertEqual(subprocess.run([sys.executable, "-I", "check_e1cf_v2_runs.py", "--out", out], capture_output=True).returncode, 0)
        res = json.load(open(out))["completeness"]
        self.assertEqual(len(res), 24)                                           # 6 systems x (rep1, rep2, rep3, swap2)
        self.assertEqual(sum(c["records"] for c in res), 6474)
        for c in res: self.assertEqual((c["missing"], c["unexpected"], c["duplicates"], c["generation_errors"]), (0, 0, 0, 0), c)

if __name__ == "__main__":
    unittest.main()
