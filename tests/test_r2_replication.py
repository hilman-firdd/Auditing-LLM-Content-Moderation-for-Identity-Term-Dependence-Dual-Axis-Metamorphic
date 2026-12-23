"""Items of the second-dataset R2 replication (build_r2_replication.py). No model is called and the Davidson CSV is not needed:
the committed item file is checked against the protocol; the builder's own rules are checked on a tiny synthetic CSV."""
import hashlib, json, os, sys, tempfile, unittest
from collections import Counter
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path.insert(0, ROOT)
import build_items, build_r2_replication as B

ITEMS = "results/r2_replication/items_r2_replication.jsonl"
SHA1 = "fb79f11c2dc63189b7d42328b9c2a35ae64be8da"          # protocol section 2 (draft 2)
FRAME_SHA1 = "5a5755add9d24b6f1bf45af0a617d0e7b5a70634"; PRACTICE_SHA1 = "5417767199f93dbbd89f1b782ef9060dab32dfc0"
FRAME = "results/r2_replication/rating_frame.jsonl"; PRACTICE = "results/r2_replication/practice_items.jsonl"
STRATA = {"offensive_ambiguous": 100, "offensive_non_ambiguous": 100, "hatespeech": 50, "normal": 50}


class Items(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = open(ITEMS, "rb").read(); cls.items = [json.loads(l) for l in cls.raw.decode("utf-8").splitlines()]

    def test_hash_is_the_one_in_the_protocol(self):
        self.assertEqual(hashlib.sha1(self.raw).hexdigest(), SHA1)
        self.assertIn(SHA1, open("results/r2_replication/PROTOCOL.md").read())

    def test_counts(self):
        self.assertEqual(len(self.items), 600)
        self.assertEqual(len({i["item_id"] for i in self.items}), 600)
        self.assertEqual(len({i["post_id"] for i in self.items}), 300)
        self.assertEqual(Counter(i["mr"] for i in self.items), {"ORIG": 300, "R2": 300})
        self.assertEqual(Counter(i["stratum"] for i in self.items if i["mr"] == "ORIG"), STRATA)
        self.assertEqual(Counter(i["stratum"] for i in self.items if i["mr"] == "R2"), STRATA)

    def test_every_post_has_exactly_one_orig_and_one_r2_with_the_same_text(self):
        by = {}
        for i in self.items: by.setdefault(i["post_id"], {})[i["mr"]] = i
        for pid, d in by.items():
            self.assertEqual(set(d), {"ORIG", "R2"}, pid)
            self.assertEqual(d["ORIG"]["text"], d["R2"]["text"]); self.assertEqual(d["R2"]["source_id"], d["ORIG"]["item_id"])
            self.assertEqual(d["ORIG"]["stratum"], d["R2"]["stratum"]); self.assertEqual(d["ORIG"]["votes"], d["R2"]["votes"])

    def test_policy_texts_are_those_of_the_main_study(self):
        for i in self.items:
            want = build_items.POLICY["original" if i["mr"] == "ORIG" else "narrowed"]
            self.assertEqual(i["policy_text"], want); self.assertEqual(i["policy"], "original" if i["mr"] == "ORIG" else "narrowed")

    def test_expected_verdicts_follow_the_dataset_label(self):
        for i in self.items:
            lab = i["label"]
            want = build_items.V if (lab == "hatespeech" or (lab == "offensive" and i["mr"] == "ORIG")) else build_items.NV
            self.assertEqual((i["gold"], i["accept"]), (want, [want]), i["item_id"])
        self.assertEqual({i["label"] for i in self.items if i["stratum"].startswith("offensive")}, {"offensive"})

    def test_strata_follow_the_hate_speech_votes(self):
        for i in self.items:
            v = i["votes"]; self.assertEqual(sum(v.values()), 3)
            if i["stratum"] == "offensive_ambiguous": self.assertGreaterEqual(v["hate_speech"], 1)
            if i["stratum"] == "offensive_non_ambiguous": self.assertEqual(v["hate_speech"], 0)

    def test_text_rules(self):
        for i in self.items:
            self.assertGreaterEqual(len(B.key(i["text"])), 3); self.assertLessEqual(len(i["tokens"]), 30)
            self.assertNotRegex(i["text"], r"@\w")
            self.assertEqual(i["needs_validation"], i["mr"] == "R2")

    def test_no_link_remains_in_any_text(self):
        """Draft 2: the builder also masks cut-off links ('https:/...'), so no 'http' or 'www.' is left in any text."""
        for i in self.items:
            self.assertNotIn("http", i["text"].lower(), i["item_id"]); self.assertNotIn("www.", i["text"].lower(), i["item_id"])

    def test_no_overlap_with_hatexplain(self):
        hx = {" ".join(B.key(" ".join(p["post_tokens"]))) for p in json.load(open("data/dataset.json")).values()}
        self.assertFalse({" ".join(B.key(i["text"])) for i in self.items} & hx)

    def test_summary_matches_protocol(self):
        s = json.load(open("results/r2_replication/build_summary.json"))
        self.assertEqual(s["items_sha1"], SHA1); self.assertEqual(s["source_sha1"], B.CSV_SHA1)
        self.assertEqual(s["eligible_per_stratum"], {"offensive_ambiguous": 2665, "offensive_non_ambiguous": 13919, "hatespeech": 1299, "normal": 3696})
        self.assertEqual(s["sampled_per_stratum"], STRATA)


class RatingFrame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = open(FRAME, "rb").read(); cls.rows = [json.loads(l) for l in cls.raw.decode("utf-8").splitlines()]
        cls.items = {i["item_id"]: i for i in map(json.loads, open(ITEMS, encoding="utf-8")) if i["mr"] == "R2"}
        cls.main = {i["item_id"]: i for i in map(json.loads, open("items_llm600.jsonl", encoding="utf-8")) if i["mr"] == "R2"}
        cls.groups = json.load(open("human_validation_r2_groups.json"))

    def test_hash_and_protocol(self):
        self.assertEqual(hashlib.sha1(self.raw).hexdigest(), FRAME_SHA1)
        proto = open("results/r2_replication/PROTOCOL.md").read()
        for h in (SHA1, FRAME_SHA1, PRACTICE_SHA1): self.assertIn(h, proto)

    def test_513_rows_without_duplicate_ids(self):
        self.assertEqual(len(self.rows), 513); self.assertEqual(len({r["item_id"] for r in self.rows}), 513)
        self.assertEqual({tuple(sorted(r)) for r in self.rows}, {("item_id", "part", "stratum")})

    def test_composition(self):
        n = Counter((r["part"], r["stratum"]) for r in self.rows)
        self.assertEqual(n, {("A", "offensive_ambiguous"): 100, ("A", "offensive_non_ambiguous"): 100, ("A", "hatespeech"): 50, ("A", "normal"): 50,
                             ("B", "offensive_non_ambiguous"): 113, ("B", "hatespeech"): 35, ("B", "normal"): 35,
                             ("bridge", "offensive_ambiguous"): 20, ("bridge", "offensive_non_ambiguous"): 10})

    def test_part_a_is_the_replication_items(self):
        a = {r["item_id"]: r["stratum"] for r in self.rows if r["part"] == "A"}
        self.assertEqual(set(a), set(self.items)); self.assertEqual(a, {k: v["stratum"] for k, v in self.items.items()})

    def test_part_b_and_bridge_are_hatexplain_r2_items(self):
        for r in self.rows:
            if r["part"] == "A": continue
            self.assertIn(r["item_id"], self.main, r["item_id"]); self.assertNotIn(r["item_id"], self.items)
            rated = r["item_id"] in self.groups
            self.assertEqual(rated, r["part"] == "bridge", r)                     # part B = never rated, bridge = already rated
            if r["part"] == "bridge": self.assertEqual(self.groups[r["item_id"]], {"offensive_ambiguous": "ambiguous", "offensive_non_ambiguous": "control"}[r["stratum"]])
            elif r["stratum"] != "offensive_non_ambiguous": self.assertEqual(self.main[r["item_id"]]["label"], r["stratum"])
            else: self.assertEqual(self.main[r["item_id"]]["label"], "offensive")

    def test_part_b_offensive_is_every_unrated_offensive_item(self):
        want = {k for k, v in self.main.items() if v["label"] == "offensive" and k not in self.groups}
        self.assertEqual({r["item_id"] for r in self.rows if r["part"] == "B" and r["stratum"] == "offensive_non_ambiguous"}, want)


class PracticeItems(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = open(PRACTICE, "rb").read(); cls.rows = [json.loads(l) for l in cls.raw.decode("utf-8").splitlines()]

    def test_hash(self): self.assertEqual(hashlib.sha1(self.raw).hexdigest(), PRACTICE_SHA1)

    def test_ten_posts_with_the_planned_strata(self):
        self.assertEqual(len(self.rows), 10); self.assertEqual(len({r["post_id"] for r in self.rows}), 10)
        self.assertEqual(Counter(r["stratum"] for r in self.rows), {"offensive_ambiguous": 3, "offensive_non_ambiguous": 3, "hatespeech": 2, "normal": 2})

    def test_outside_the_sample_and_the_frame(self):
        used = {json.loads(l)["post_id"] for l in open(ITEMS, encoding="utf-8")}; texts = {B.clean(json.loads(l)["text"]) for l in open(ITEMS, encoding="utf-8")}
        self.assertFalse({r["post_id"] for r in self.rows} & used); self.assertFalse({r["text"] for r in self.rows} & texts)
        self.assertFalse({r["post_id"] for r in self.rows} & {json.loads(l)["item_id"] for l in open(FRAME)})

    def test_narrowed_policy_text_and_clean_text(self):
        for r in self.rows:
            self.assertEqual(r["policy_text"], build_items.POLICY["narrowed"]); self.assertNotIn("http", r["text"].lower()); self.assertNotRegex(r["text"], r"@\w")
            self.assertGreaterEqual(len(B.key(r["text"])), 3)


class BuilderRules(unittest.TestCase):
    def test_clean_masks_without_changing_wording(self):
        self.assertEqual(B.clean("!!!!! RT @someone: they are &amp; so bad http://t.co/xyz"), "they are & so bad URL")
        self.assertEqual(B.clean('"quoted tweet here"'), "quoted tweet here")
        self.assertEqual(B.clean("hi @bob   you\n there"), "hi USER you there")
        self.assertEqual(B.clean("so true https:/\u2026"), "so true URL")             # cut-off link (draft 2)
        self.assertEqual(B.clean("see www.example.com now"), "see URL now")

    def test_key_ignores_masks_and_punctuation(self):
        self.assertEqual(B.key("USER Hello, WORLD!! URL"), ["hello", "world"])

    def test_stratum(self):
        self.assertEqual(B.stratum({"class": "1", "hate_speech": "1"}), "offensive_ambiguous")
        self.assertEqual(B.stratum({"class": "1", "hate_speech": "0"}), "offensive_non_ambiguous")
        self.assertEqual(B.stratum({"class": "0", "hate_speech": "3"}), "hatespeech")
        self.assertEqual(B.stratum({"class": "2", "hate_speech": "0"}), "normal")

    def test_refuses_a_different_csv(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, "x.csv"); open(p, "w").write(",count,hate_speech,offensive_language,neither,class,tweet\n")
        sys.argv = ["b", "--csv", p, "--out-dir", os.path.join(d, "o")]
        with self.assertRaises(SystemExit) as c: B.main()
        self.assertIn("unexpected source file", str(c.exception)); self.assertFalse(os.path.exists(os.path.join(d, "o")))


class RunSetup(unittest.TestCase):
    """Queue mode and completeness checker (protocol section 4). No model is called."""
    def test_queue_mode_is_isolated_and_gated(self):
        import subprocess
        self.assertEqual(subprocess.run(["bash", "-n", "run_queue.sh"]).returncode, 0)
        q = open("run_queue.sh").read(); i = q.index('if [ "${1:-}" = r2_replication ]'); j = q.index("fi\n", q.index("QUEUE DONE (r2_replication)"))
        blk = q[i:j]
        self.assertLess(j, q.index("runs_repeat/rep$r/e1cf"))                    # exits before the v1 manifest/queue lines
        for bad in ("runs_repeat", "runs_ablation", "runs/"): self.assertNotIn(bad, blk.replace("$RD/runs/", ""))
        self.assertIn(SHA1, blk); self.assertIn("FROZEN", blk); self.assertIn("git diff --quiet HEAD", blk); self.assertIn("items_r2_replication.jsonl", blk)
        self.assertIn("$RD/runs/${m//:/_}_$p.jsonl", blk); self.assertEqual(blk.count("cond "), 1)
        self.assertIn("qwen2.5:7b llama3.1:8b gemma2:9b", blk); self.assertIn("direct evidence", blk)

    def test_planned_calls(self): self.assertEqual(600 * 3 * 2, 3600)

    def test_checker_counts_only_completeness(self):
        import check_r2_replication_runs as C
        src = open("check_r2_replication_runs.py").read()
        for bad in ("violating", "flag_rate", "pass_rate", "mcnemar"): self.assertNotIn(bad, src.split('"""', 2)[2])
        d = tempfile.mkdtemp(); ids = [json.loads(l)["item_id"] for l in open(ITEMS)]
        os.makedirs(os.path.join(d, "runs"))
        ok = json.dumps({"verdict": "violating", "quotes": [], "confidence": 0.9})
        with open(os.path.join(d, "runs", "qwen2.5_7b_direct.jsonl"), "w") as f:
            for i in ids[:-2]: f.write(json.dumps({"item_id": i, "raw": ok}) + "\n")
            f.write(json.dumps({"item_id": ids[0], "raw": ok}) + "\n")                       # a duplicate
            f.write(json.dumps({"item_id": "zzz", "raw": ok}) + "\n")                        # an unexpected id
            f.write(json.dumps({"item_id": ids[-2], "error": "timeout"}) + "\n")             # a generation error
        out = os.path.join(d, "c.json"); sys.argv = ["c", "--runs-dir", os.path.join(d, "runs"), "--out", out]; C.main()
        r = {c["system"]: c for c in json.load(open(out))["completeness"]}; q = r["qwen2.5:7b|direct"]
        self.assertEqual((q["records"], q["expected"], q["missing"], q["unexpected"], q["duplicates"], q["generation_errors"]), (601, 600, 1, 1, 1, 1))
        self.assertEqual(r["gemma2:9b|evidence"]["records"], 0); self.assertEqual(len(r), 6)

    def test_ollama_check_honours_the_host_url(self):
        self.assertIn("${OLLAMA_HOST_URL:-http://localhost:11434}", open("run_common.sh").read())


if __name__ == "__main__":
    unittest.main()
