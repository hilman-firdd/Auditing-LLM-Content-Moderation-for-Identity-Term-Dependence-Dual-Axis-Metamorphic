#!/usr/bin/env python3
"""
build_r2_rating_frame.py - which posts are rated in the R2 replication (protocol sections 2 and 3). No model output is read.

  python build_r2_rating_frame.py --csv <path>/labeled_data.csv [--out-dir results/r2_replication]

Writes rating_frame.jsonl (item_id, part, stratum; no text) and practice_items.jsonl.
  part A         the 300 R2 items of items_r2_replication.jsonl
  part B         HateXplain R2 items without a rating: all 113 non-ambiguous offensive, 35 hate speech, 35 normal
  bridge         30 of the 87 items already rated in rounds 1-2 (20 ambiguous, 10 non-ambiguous), rated again with the neutral question
  practice       10 Davidson posts outside the sample (3 ambiguous, 3 non-ambiguous, 2 hate speech, 2 normal), not analysed
Every draw uses a new random.Random(seed) on sorted ids, so no draw depends on another.
"""
import argparse, hashlib, json, os, random
from collections import Counter
from build_items import POLICY
from build_r2_replication import eligible

PART_B = {"hatespeech": 35, "normal": 35}; BRIDGE = {"ambiguous": 20, "control": 10}
PRACTICE = {"offensive_ambiguous": 3, "offensive_non_ambiguous": 3, "hatespeech": 2, "normal": 2}
SEED, SEED_PRACTICE = 42, 43
NAME = {"ambiguous": "offensive_ambiguous", "control": "offensive_non_ambiguous"}


def draw(ids, n, seed): return sorted(random.Random(seed).sample(sorted(ids), n))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--csv", required=True); ap.add_argument("--hatexplain", default="data/dataset.json")
    ap.add_argument("--out-dir", default="results/r2_replication"); a = ap.parse_args()
    A = [i for i in map(json.loads, open(os.path.join(a.out_dir, "items_r2_replication.jsonl"), encoding="utf-8")) if i["mr"] == "R2"]
    H = [i for i in map(json.loads, open("items_llm600.jsonl", encoding="utf-8")) if i["mr"] == "R2"]
    rated = json.load(open("human_validation_r2_groups.json"))
    rows = [{"item_id": i["item_id"], "part": "A", "stratum": i["stratum"]} for i in A]
    rows += [{"item_id": i["item_id"], "part": "B", "stratum": "offensive_non_ambiguous"} for i in H if i["label"] == "offensive" and i["item_id"] not in rated]
    for lab, n in PART_B.items(): rows += [{"item_id": x, "part": "B", "stratum": lab} for x in draw([i["item_id"] for i in H if i["label"] == lab], n, SEED)]
    for g, n in BRIDGE.items(): rows += [{"item_id": x, "part": "bridge", "stratum": NAME[g]} for x in draw([k for k, v in rated.items() if v == g], n, SEED)]
    n = Counter((r["part"], r["stratum"]) for r in rows)
    assert len(rows) == len({r["item_id"] for r in rows}) == 513 and n["B", "offensive_non_ambiguous"] == 113, n
    p = os.path.join(a.out_dir, "rating_frame.jsonl")
    with open(p, "w", encoding="utf-8") as f: f.writelines(json.dumps(r) + "\n" for r in sorted(rows, key=lambda r: (r["part"], r["item_id"])))
    frame, _, _ = eligible(a.csv, a.hatexplain); used = {i["post_id"] for i in A}; pr = []
    for s, k in PRACTICE.items():
        pool = {rid: t for rid, t, _ in frame[s] if f"davidson2017_{rid}" not in used}
        pr += [{"post_id": f"davidson2017_{rid}", "stratum": s, "policy_text": POLICY["narrowed"], "text": pool[rid]} for rid in draw(pool, k, SEED_PRACTICE)]
    q = os.path.join(a.out_dir, "practice_items.jsonl")
    with open(q, "w", encoding="utf-8") as f: f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in pr)
    sha = lambda x: hashlib.sha1(open(x, "rb").read()).hexdigest()
    print(json.dumps({"rows": len(rows), "counts": {" / ".join(k): v for k, v in sorted(n.items())}, "rating_frame_sha1": sha(p), "practice": len(pr), "practice_sha1": sha(q)}, indent=1))


if __name__ == "__main__":
    main()
