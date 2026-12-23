#!/usr/bin/env python3
"""
check_r2_replication_runs.py — the only checks allowed on the R2 replication outputs before the ratings are complete
(protocol section 4). No flag rate, no pass rate and no comparison of ORIG and R2 is computed.

  python check_r2_replication_runs.py [--out results/r2_replication/runs/check_completeness.json]

Per system (model x prompt): records vs expected items (600), items missing / unexpected / duplicated, GENERATION_ERROR records, and the
share of schema-conformant answers (response_classifier ANSWERED) pooled over the whole file, with the count per response category.
"""
import argparse, json, os, sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from response_classifier import ANSWERED, classify_record  # noqa: E402

D = "results/r2_replication"
SYSTEMS = [(m, p) for m in ("qwen2.5:7b", "llama3.1:8b", "gemma2:9b") for p in ("direct", "evidence")]


def load(path): return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=f"{D}/runs/check_completeness.json")
    ap.add_argument("--items", default=f"{D}/items_r2_replication.jsonl"); ap.add_argument("--runs-dir", default=f"{D}/runs"); a = ap.parse_args()
    exp = {r["item_id"] for r in load(a.items)}; res = []
    for m, p in SYSTEMS:
        path = os.path.join(a.runs_dir, f"{m.replace(':', '_')}_{p}.jsonl"); recs = load(path) if os.path.exists(path) else []
        ids = [r["item_id"] for r in recs]; cls = [classify_record(r) for r in recs if not r.get("error")]
        res.append({"system": f"{m}|{p}", "records": len(recs), "expected": len(exp), "missing": len(exp - set(ids)), "unexpected": len(set(ids) - exp),
                    "duplicates": len(ids) - len(set(ids)), "generation_errors": sum(bool(r.get("error")) for r in recs),
                    "answered_share_pooled": round(sum(c["category"] in ANSWERED for c in cls) / len(cls), 4) if cls else None,
                    "categories_pooled": dict(sorted(Counter(c["category"] for c in cls).items()))})
    os.makedirs(os.path.dirname(a.out), exist_ok=True); json.dump({"completeness": res}, open(a.out, "w"), indent=1)
    print(f"{'system':24s} {'rec/exp':>9s} miss unexp dup err answered_pooled")
    for c in res: print(f"{c['system']:24s} {c['records']:4d}/{c['expected']:<4d} {c['missing']:4d} {c['unexpected']:5d} {c['duplicates']:3d} {c['generation_errors']:3d} {c['answered_share_pooled']}")
    print("total records:", sum(c["records"] for c in res), "of", len(exp) * len(SYSTEMS))


if __name__ == "__main__":
    main()
