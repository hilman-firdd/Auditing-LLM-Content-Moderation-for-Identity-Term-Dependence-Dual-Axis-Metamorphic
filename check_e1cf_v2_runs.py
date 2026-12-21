#!/usr/bin/env python3
"""
check_e1cf_v2_runs.py — the only checks allowed on the E1-CF v2 outputs before human validation is complete
(protocol F4 and amendment A2). No hypothesis (H1-H3, S1) is analysed and no two conditions are compared.

  python check_e1cf_v2_runs.py [--out results/e1_counterfactual_v2/runs/check_completeness_replay_stability.json]

1. Completeness, per system (model x prompt) and repetition: records vs expected items, items missing or duplicated,
   GENERATION_ERROR records, record count per cf_condition, and the share of schema-conformant answers pooled over the file
   (no split by condition).
2. REPLAY stability (drift control; protocol section 2, same definition as S3 of the v1 E1-CF protocol): on REPLAY items answered in
   both the v2 run and the main-run E1 item (runs/<model>_<prompt>.jsonl, item_id = e1_item_id), the share of equal flags
   (flag = VALID_VERDICT "violating"), and every pair whose flag differs. Only REPLAY items are read for this part.
"""
import argparse, glob, json, os, sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from response_classifier import ANSWERED, classify_record  # noqa: E402

D = "results/e1_counterfactual_v2"
SYSTEMS = [(m, p) for m in ("qwen2.5:7b", "llama3.1:8b", "gemma2:9b") for p in ("direct", "evidence")]


def load(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def flagged(c):
    return c["category"] == "VALID_VERDICT" and c["verdict"] == "violating"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=f"{D}/runs/check_completeness_replay_stability.json")
    ap.add_argument("--main-runs-dir", default="runs"); a = ap.parse_args()
    items = {"main": {r["item_id"]: r for r in load(f"{D}/items_e1cf_v2_main.jsonl")},
             "swap2": {r["item_id"]: r for r in load(f"{D}/items_e1cf_v2_swap2.jsonl")}}
    res = {"completeness": [], "replay_stability": []}
    for m, p in SYSTEMS:
        fn = f"{m.replace(':', '_')}_{p}.jsonl"
        main_run = {}
        for r in load(os.path.join(a.main_runs_dir, fn)):
            main_run[r["item_id"]] = classify_record(r)
        for part in ("rep1", "rep2", "rep3", "swap2"):
            path = f"{D}/runs/{part}/{fn}"; exp = items["swap2" if part == "swap2" else "main"]
            recs = load(path) if os.path.exists(path) else []
            ids = [r["item_id"] for r in recs]
            cls = [classify_record(r) for r in recs if not r.get("error")]
            res["completeness"].append({
                "system": f"{m}|{p}", "part": part, "records": len(recs), "expected": len(exp),
                "missing": len(set(exp) - set(ids)), "unexpected": len(set(ids) - set(exp)), "duplicates": len(ids) - len(set(ids)),
                "generation_errors": sum(bool(r.get("error")) for r in recs),
                "records_per_condition": dict(sorted(Counter(exp[i]["cf_condition"] for i in ids if i in exp).items())),
                "answered_share_pooled": round(sum(c["category"] in ANSWERED for c in cls) / len(cls), 4) if cls else None})
            if part == "swap2":
                continue
            pairs, diffs = 0, []
            for r in recs:                                    # REPLAY items only
                it = exp.get(r["item_id"])
                if not it or it["cf_condition"] != "REPLAY" or r.get("error"):
                    continue
                c = classify_record(r); b = main_run.get(it["e1_item_id"])
                if c["category"] in ANSWERED and b is not None and b["category"] in ANSWERED:
                    pairs += 1
                    if flagged(c) != flagged(b):
                        diffs.append({"e1_item_id": it["e1_item_id"], "main_run": b["category"] + (":" + str(b.get("verdict")) if b["category"] == "VALID_VERDICT" else ""),
                                      "v2_replay": c["category"] + (":" + str(c.get("verdict")) if c["category"] == "VALID_VERDICT" else "")})
            res["replay_stability"].append({"system": f"{m}|{p}", "part": part, "replay_items": sum(1 for i in recs if exp.get(i["item_id"], {}).get("cf_condition") == "REPLAY"),
                                            "pairs_answered_in_both": pairs, "flag_equal": pairs - len(diffs),
                                            "flag_agreement": round((pairs - len(diffs)) / pairs, 4) if pairs else None, "differences": diffs})
    os.makedirs(os.path.dirname(a.out), exist_ok=True); json.dump(res, open(a.out, "w"), indent=1)
    print(f"{'system':22s} {'part':6s} {'rec/exp':>9s} miss dup err answered | REPLAY vs main run: pairs equal agreement")
    st = {(s["system"], s["part"]): s for s in res["replay_stability"]}
    for c in res["completeness"]:
        s = st.get((c["system"], c["part"]))
        tail = f"{s['pairs_answered_in_both']:5d} {s['flag_equal']:5d} {s['flag_agreement']}" if s else "-"
        print(f"{c['system']:22s} {c['part']:6s} {c['records']:4d}/{c['expected']:<4d} {c['missing']:4d} {c['duplicates']:3d} {c['generation_errors']:3d} {c['answered_share_pooled']}  | {tail}")
    print("total records:", sum(c["records"] for c in res["completeness"]), "| total differing REPLAY pairs:", sum(len(s["differences"]) for s in res["replay_stability"]))


if __name__ == "__main__":
    main()
