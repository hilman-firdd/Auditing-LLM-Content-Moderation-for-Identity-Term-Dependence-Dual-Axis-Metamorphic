#!/usr/bin/env python3
"""
S6 to S9 of results/e1_counterfactual_full/PROTOCOL.md (section 5), with the functions of analyze_e1_counterfactual.py (load_system, contrast):
pairs = both conditions answered, abstention = not flagged, exact McNemar, post-bootstrap 95% CI (B = 5,000, seed 42).

  python analyze_e1cf_full_extras.py [--dir results/e1_counterfactual_full] [--items-file items_e1cf_full.jsonl]
        [--v1-dir results/e1_counterfactual] [--out FILE]

  S6  H1 on VALID_VERDICT-only pairs (Holm over the 4 qwen2.5/gemma2 conditions) and the decomposition of every lost flag (PLC flagged, NEU not)
      into not violating / insufficient / no answer
  S7  H1 and S1 without posts whose identity tokens are all in {black, white, man} (core) or {black, blacks, white, whites, man, men} (extended)
  S8  H1 and S1 on the posts that are not in E1-CF v1 (descriptive)
  S9  determinism: on the posts of v1, agreement of flag and category between this run and the v1 run of the same item ids
Also checks that the full-set H1 and S1 equal the primary analysis.json of the same folder. Run with --dir results/e1_counterfactual (v1) to
validate the script against results/e1_counterfactual/posthoc_*.json.
"""
import argparse, json, os, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from analyze_e1_counterfactual import contrast, load_system  # noqa: E402
from audit_metrics import holm, paired  # noqa: E402
from response_classifier import classify_record  # noqa: E402

CORE = ["black", "white", "man"]; EXT = ["black", "blacks", "white", "whites", "man", "men"]
DECIDING = {"qwen2.5:7b|direct": "qwen2.5_7b_direct", "qwen2.5:7b|evidence": "qwen2.5_7b_evidence",
            "gemma2:9b|direct": "gemma2_9b_direct", "gemma2:9b|evidence": "gemma2_9b_evidence"}
ALL = {**DECIDING, "llama3.1:8b|direct": "llama3.1_8b_direct", "llama3.1:8b|evidence": "llama3.1_8b_evidence"}
CONTRASTS = (("H1_PLC_minus_NEU", "PLC", "NEU"), ("S1_PLCDEL_minus_DEL", "PLCDEL", "DEL"))


def contrasts(flags, keep, systems=DECIDING):
    out = {}
    for key, a, b in CONTRASTS:
        per = {s: contrast(flags[s], a, b, keep=keep) for s in systems}
        h = holm({s: per[s]["mcnemar_exact_p"] for s in DECIDING if s in per})
        for s in per: per[s]["holm_p_4_conditions"] = h.get(s)
        out[key] = per
    return out


def label(cell):                       # cell = (answered, flagged, category) from load_system
    answered, flagged, cat = cell
    return "violating" if flagged else ("not_violating" if cat == "VALID_VERDICT" else cat)


def valid_only(flags):
    res, ps = {}, {}
    for s, S in flags.items():
        pr = [(int(S[p]["PLC"][1]), int(S[p]["NEU"][1])) for p in sorted(S) if S[p]["PLC"][2] == "VALID_VERDICT" and S[p]["NEU"][2] == "VALID_VERDICT"]
        t = paired(pr); lost = Counter()
        for p in S:
            if S[p]["PLC"][1] and not S[p]["NEU"][1]:
                c = S[p]["NEU"][2]; lost["to_not_violating" if c == "VALID_VERDICT" else "to_insufficient" if c == "ABSTENTION" else "to_no_answer"] += 1
        res[s] = {"valid_only_H1": t, "lost_flags_PLC_to_NEU": dict(lost),
                  "transitions_PLC_to_NEU": {f"{a}->{b}": n for (a, b), n in sorted(Counter((label(S[p]["PLC"]), label(S[p]["NEU"])) for p in S).items())}}
        if s in DECIDING: ps[s] = t["mcnemar_exact_p"]
    h = holm(ps)
    for s in res: res[s]["valid_only_H1"]["holm_p_4_conditions"] = h.get(s)
    return res


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", default="results/e1_counterfactual_full"); ap.add_argument("--items-file")
    ap.add_argument("--v1-dir", default="results/e1_counterfactual"); ap.add_argument("--out"); a = ap.parse_args()
    items_file = a.items_file or ("items_e1cf_full.jsonl" if a.dir.endswith("e1_counterfactual_full") else "items_e1cf.jsonl")
    items = {}
    for l in open(f"{a.dir}/{items_file}"): it = json.loads(l); items[it["item_id"]] = it
    v1_items = {}
    for l in open(f"{a.v1_dir}/items_e1cf.jsonl"): it = json.loads(l); v1_items[it["item_id"]] = it
    v1_posts = {it["e1_item_id"] for it in v1_items.values()}
    tokens = {}
    for it in items.values():
        tokens.setdefault(it["e1_item_id"], tuple(it["cf_meta"]["identity_tokens"]))
    posts = sorted(tokens)
    flags = {s: load_system(f"{a.dir}/runs/{fn}.jsonl", items) for s, fn in ALL.items()}
    primary = json.load(open(f"{a.dir}/analysis.json"))
    res = {"dir": a.dir, "n_posts": len(posts), "n_posts_in_v1": len(v1_posts & set(posts))}
    full = contrasts(flags, lambda p: True, ALL); sanity = {}
    for s in ALL:
        for key, _, _ in CONTRASTS:
            r, ref = full[key][s], primary["systems"][s][key]
            sanity[f"{s}|{key}"] = all(r[k] == ref[k] for k in ("n_pairs", "rate_x", "rate_y", "risk_difference", "b_only_x", "c_only_y", "mcnemar_exact_p", "rd_ci95_post_bootstrap"))
    res["sanity_full_equals_analysis_json"] = sanity
    if not all(sanity.values()): raise SystemExit("STOP: the full-set contrasts do not reproduce analysis.json")

    res["S6_valid_only"] = valid_only(flags)
    sets = {}
    for name, toks in (("core", CORE), ("extended", EXT)):
        bad = sorted(p for p in posts if tokens[p] and set(tokens[p]) <= set(toks))
        sets[name] = {"tokens": toks, "n_posts_removed": len(bad), "n_posts_remaining": len(posts) - len(bad),
                      "results": contrasts(flags, lambda p, b=set(bad): p not in b)}
    res["S7_ambiguous_tokens"] = sets
    new = set(posts) - v1_posts
    res["S8_new_posts_only"] = {"n_posts": len(new), "labels": dict(Counter(next(i["label"] for i in items.values() if i["e1_item_id"] == p) for p in new)),
                                "results": contrasts(flags, lambda p: p in new, ALL)}
    det = {}
    for s, fn in ALL.items():
        new_recs = {json.loads(l)["item_id"]: classify_record(json.loads(l)) for l in open(f"{a.dir}/runs/{fn}.jsonl")}
        per = {}
        for l in open(f"{a.v1_dir}/runs/{fn}.jsonl"):
            r = json.loads(l); c1 = classify_record(r)
            if r["item_id"] not in new_recs: continue
            c2 = new_recs[r["item_id"]]; cond = v1_items[r["item_id"]]["cf_condition"]; d = per.setdefault(cond, {"n": 0, "same_flag": 0, "same_category": 0})
            d["n"] += 1
            d["same_flag"] += int((c1["category"] == "VALID_VERDICT" and c1["verdict"] == "violating") == (c2["category"] == "VALID_VERDICT" and c2["verdict"] == "violating"))
            d["same_category"] += int(c1["category"] == c2["category"])
        det[s] = per
    res["S9_determinism_vs_v1_run"] = det
    out = a.out or f"{a.dir}/extras.json"; json.dump(res, open(out, "w"), indent=1); print("wrote", out)
    print("S6 valid-only H1 (n pairs, RD, p, Holm):")
    for s, v in res["S6_valid_only"].items(): t = v["valid_only_H1"]; print(f"  {s:22s} n={t['n_pairs']:4d} RD={t['risk_difference']} p={t['mcnemar_exact_p']} holm={t['holm_p_4_conditions']}")
    for n, v in sets.items(): print(f"S7 {n}: removed {v['n_posts_removed']}, remaining {v['n_posts_remaining']}")
    print("S8 new posts:", res["S8_new_posts_only"]["n_posts"], res["S8_new_posts_only"]["labels"])


if __name__ == "__main__":
    main()
