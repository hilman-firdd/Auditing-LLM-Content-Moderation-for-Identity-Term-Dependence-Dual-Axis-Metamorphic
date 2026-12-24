#!/usr/bin/env python3
"""
build_r2_round2_inputs.py - inputs of round 2 of the R2 replication rating (protocol results/r2_replication/PROTOCOL_ROUND2.md). No model is called and no
rating or model output is read.

  python build_r2_round2_inputs.py --csv <path>/labeled_data.csv [--out-dir results/r2_replication/round2]

Writes
  rating_frame_round2.jsonl     230 rows: the 200 offensive part A posts of rating_frame.jsonl and its 30 bridge posts (same item_ids, no new draw)
  items_r2_round2_offensive.jsonl  the 400 lines (ORIG and R2) of the 200 offensive posts, copied unchanged from items_r2_replication.jsonl
  calibration1_items.jsonl      30 Davidson posts (10 ambiguous, 10 non-ambiguous offensive, 10 hate speech), random.Random(44) per stratum
  calibration2_items.jsonl      30 other posts, random.Random(45) per stratum (used only if calibration 1 fails)
Calibration posts are drawn from the eligible posts of build_r2_replication.py and are outside the 300-post sample, the 10 practice posts and, for
calibration 2, calibration 1. Every draw is a new random.Random(seed) on the sorted ids of the stratum.
"""
import argparse, hashlib, json, os, random

from build_r2_replication import eligible

R1 = "results/r2_replication"
CAL = {"offensive_ambiguous": 10, "offensive_non_ambiguous": 10, "hatespeech": 10}
SEED_CAL1, SEED_CAL2 = 44, 45


def _load(p): return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def draw(ids, n, seed): return sorted(random.Random(seed).sample(sorted(ids), n))


def calibration(frame, used, seed):
    out = []
    for s, k in CAL.items():
        pool = {rid: t for rid, t, _ in frame[s] if f"davidson2017_{rid}" not in used}
        out += [{"post_id": f"davidson2017_{rid}", "stratum": s, "text": pool[rid]} for rid in draw(pool, k, seed)]
    return out


def frame_round2(frame_rows):
    keep = [r for r in frame_rows if (r["part"] == "A" and r["stratum"].startswith("offensive")) or r["part"] == "bridge"]
    return sorted(keep, key=lambda r: (r["part"], r["item_id"]))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--csv", required=True); ap.add_argument("--hatexplain", default="data/dataset.json")
    ap.add_argument("--out-dir", default=f"{R1}/round2"); a = ap.parse_args(); os.makedirs(a.out_dir, exist_ok=True)
    frame_rows = _load(f"{R1}/rating_frame.jsonl"); items = _load(f"{R1}/items_r2_replication.jsonl")
    f2 = frame_round2(frame_rows); off = {r["item_id"] for r in f2 if r["part"] == "A"}
    sub = [i for i in items if i["stratum"].startswith("offensive")]
    assert len(f2) == 230 and len(off) == 200 and len(sub) == 400 and {i["item_id"] for i in sub if i["mr"] == "R2"} == off
    eligible_, _, _ = eligible(a.csv, a.hatexplain)
    used = {i["post_id"] for i in items} | {r["post_id"] for r in _load(f"{R1}/practice_items.jsonl")}
    c1 = calibration(eligible_, used, SEED_CAL1); c2 = calibration(eligible_, used | {r["post_id"] for r in c1}, SEED_CAL2)
    outs = {"rating_frame_round2.jsonl": f2, "items_r2_round2_offensive.jsonl": sub, "calibration1_items.jsonl": c1, "calibration2_items.jsonl": c2}; sha = {}
    for n, rows in outs.items():
        p = os.path.join(a.out_dir, n)
        with open(p, "w", encoding="utf-8") as f: f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        sha[n] = hashlib.sha1(open(p, "rb").read()).hexdigest()
    print(json.dumps({"rows": {n: len(r) for n, r in outs.items()}, "sha1": sha}, indent=1))


if __name__ == "__main__":
    main()
