#!/usr/bin/env python3
"""
Build the E1-CF items for the full HateXplain test split (protocol: results/e1_counterfactual_full/PROTOCOL.md, section 2). No model is called.

  python build_e1cf_full.py   -> results/e1_counterfactual_full/items_e1cf_full.jsonl, build_summary.json

Same selection rule and the same text variants as build_e1_counterfactual.py (its `variants` and `iid` are reused), applied to items_test_full.jsonl.
The build stops when the counts differ from the ones fixed in the protocol (265 posts: 145 hate speech, 120 offensive; 3 posts without enough
placebo candidates; 1,325 items) or when any of the 440 items of E1-CF v1 differs in item id or text.
"""
import hashlib, importlib.util, json, os
from collections import Counter

OUT = "results/e1_counterfactual_full"
EXPECTED = {"posts": 265, "items": 1325, "labels": {"hatespeech": 145, "offensive": 120}, "skipped_no_placebo": 3, "e1_with_text": 1098, "no_identity_token": 830}
KEYS = ("source_id", "post_id", "axis", "relation", "policy", "policy_text", "label", "gold", "accept", "accept_lenient", "gold_evidence", "targets", "erased")


def load_v1_builder():
    spec = importlib.util.spec_from_file_location("b1", os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_e1_counterfactual.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def build(src="items_test_full.jsonl", check=True):
    b1 = load_v1_builder(); rows, skipped, noid, e1 = [], [], 0, 0
    for l in open(src):
        it = json.loads(l)
        if it["mr"] != "E1" or not it.get("text"): continue
        e1 += 1; v = b1.variants(it)
        if v is None: noid += 1; continue
        texts, meta = v
        if "PLC" not in texts: skipped.append(it["item_id"]); continue
        for cond, tk in texts.items():
            rows.append({**{k: it[k] for k in KEYS}, "item_id": b1.iid(it["item_id"], "E1CF", cond), "mr": "E1CF", "cf_condition": cond,
                         "e1_item_id": it["item_id"], "text": " ".join(tk), "tokens": tk, "cf_meta": meta})
    labels = Counter(r["label"] for r in rows if r["cf_condition"] == "REPLAY")
    summ = {"posts": len({r["e1_item_id"] for r in rows}), "items": len(rows), "labels": dict(labels), "skipped_no_placebo": len(skipped),
            "skipped_no_placebo_e1_item_ids": sorted(skipped), "e1_with_text": e1, "no_identity_token": noid}
    if check:
        got = {k: summ[k] for k in EXPECTED}
        if got != EXPECTED: raise SystemExit(f"counts differ from the protocol: {got} != {EXPECTED}")
        v1 = {r["item_id"]: r for r in (json.loads(l) for l in open("results/e1_counterfactual/items_e1cf.jsonl"))}
        new = {r["item_id"]: r for r in rows}
        bad = [i for i, r in v1.items() if i not in new or new[i]["text"] != r["text"] or new[i]["e1_item_id"] != r["e1_item_id"]]
        if len(v1) != 440 or bad: raise SystemExit(f"{len(bad)} of the {len(v1)} v1 items differ or are missing")
        summ["v1_items_identical"] = len(v1)
    return rows, summ


def main():
    rows, summ = build(); os.makedirs(OUT, exist_ok=True)
    with open(f"{OUT}/items_e1cf_full.jsonl", "w") as f:
        for r in rows: f.write(json.dumps(r) + "\n")
    summ["items_sha1"] = hashlib.sha1(open(f"{OUT}/items_e1cf_full.jsonl", "rb").read()).hexdigest()
    json.dump(summ, open(f"{OUT}/build_summary.json", "w"), indent=1)
    print({k: v for k, v in summ.items() if k != "skipped_no_placebo_e1_item_ids"})


if __name__ == "__main__":
    main()
