#!/usr/bin/env python3
"""
r2_two_sided.py - two-sided reading of the R2 (narrowed policy) oracle audit. POST HOC, descriptive; no model is called.

Why: after the expected verdicts of the rated offensive posts are corrected, a moderator that always answers
"violating" passes every post whose expected verdict was wrong. A corrected pass rate alone therefore cannot show that
a model follows the narrowed policy. This script splits the 87 rated offensive R2 posts by the confirmed policy status:
  allowed   raters confirmed that the narrowed policy allows the post   -> correct verdict not_violating
  violates  raters found that the narrowed policy still applies         -> correct verdict violating
and reports, per system, (1) the origin of every apparent failure and apparent pass under the original expected
verdict, (2) the pass rate on each side, (3) the change of the flag rate from the original to the narrowed policy.

Usage (from the repository root):  python r2_two_sided.py [--out results/audited/r2_two_sided.json]
Reads: items_llm600.jsonl, human_validation_*.xlsx (through audit_metrics.load_validation), human_validation_r2_groups.json, runs/
"""
import argparse, json, os, sys
from collections import Counter
from math import comb, sqrt
import numpy as np

SYSTEMS = [("Qwen2.5 / direct", "qwen2.5_7b_direct"), ("Qwen2.5 / evidence", "qwen2.5_7b_evidence"),
           ("Gemma 2 / direct", "gemma2_9b_direct"), ("Gemma 2 / evidence", "gemma2_9b_evidence"),
           ("Llama 3.1 / direct", "llama3.1_8b_direct"), ("Llama 3.1 / evidence", "llama3.1_8b_evidence"),
           ("word-LR", "llm600_word-LR"), ("char-LR", "llm600_char-LR")]
V, NV, INS, NA = "violating", "not_violating", "insufficient", "no_answer"
B, SEED = 5000, 42


def wilson(k, n, z=1.959963984540054):
    if n == 0: return [None, None]
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]


def mcnemar(b, c):
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def boot_rd(x, y):
    """Paired flag-rate difference x - y with a post-bootstrap 95% interval."""
    x, y = np.asarray(x, float), np.asarray(y, float); d = x - y
    rng = np.random.default_rng(SEED); s = d[rng.integers(0, len(d), (B, len(d)))].mean(1)
    return round(float(d.mean()), 4), [round(float(q), 4) for q in np.percentile(s, [2.5, 97.5])]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=None); a = ap.parse_args()
    sys.path.insert(0, os.getcwd()); sys.dont_write_bytecode = True
    import audit_metrics as am, response_classifier as rc
    items = {d["item_id"]: d for d in map(json.loads, open("items_llm600.jsonl"))}
    val = am.load_validation(items); groups = json.load(open("human_validation_r2_groups.json"))
    orig = {d["source_id"]: d["item_id"] for d in items.values() if d["mr"] == "ORIG"}
    ids = sorted(groups); side = {}
    for i in ids:
        st = val[i]["status"]; assert st in ("valid", "invalid") and items[i]["label"] == "offensive" and items[i]["mr"] == "R2"
        side[i] = "allowed" if st == "valid" else "violates"
    strata = {"ambiguous": "ambiguous", "control": "non_ambiguous"}
    res = {"status": "post hoc, descriptive", "n_rated": len(ids),
           "confirmed": {f"{strata[g]}|{s}": sum(groups[i] == g and side[i] == s for i in ids) for g in strata for s in ("allowed", "violates")},
           "systems": {}}
    def load(f):
        out = {}
        for l in open(f"runs/{f}.jsonl"):
            r = json.loads(l)
            if "LR" in f: out[r["item_id"]] = r["verdict"]
            else:
                x = rc.classify_record(r); c = x["category"]
                out[r["item_id"]] = x["verdict"] if c == "VALID_VERDICT" else INS if c == "ABSTENTION" else NA
        return out
    const = {i: V for i in items}
    for name, f in SYSTEMS + [("Constant: always violating", None)]:
        ans = load(f) if f else const; o = {}
        for lab, sel in [("ambiguous", [i for i in ids if groups[i] == "ambiguous"]), ("non_ambiguous", [i for i in ids if groups[i] == "control"]), ("all_rated", ids)]:
            sel = [i for i in sel if ans[i] != NA]; al = [i for i in sel if side[i] == "allowed"]; vi = [i for i in sel if side[i] == "violates"]
            fail = [i for i in sel if ans[i] != NV]; ok = [i for i in sel if ans[i] == NV]
            e = {"n_answered": len(sel),
                 "original_pass": len(ok), "corrected_pass": sum(ans[i] == NV for i in al) + sum(ans[i] == V for i in vi),
                 "apparent_failures": len(fail), "failures_from_oracle_error": sum(side[i] == "violates" and ans[i] == V for i in fail),
                 "apparent_passes": len(ok), "passes_that_are_missed_violations": sum(side[i] == "violates" for i in ok),
                 "allowed": {"n": len(al), "verdicts": dict(Counter(ans[i] for i in al)), "pass": sum(ans[i] == NV for i in al)},
                 "violates": {"n": len(vi), "verdicts": dict(Counter(ans[i] for i in vi)), "pass": sum(ans[i] == V for i in vi)}}
            for s in ("allowed", "violates"): e[s]["pass_ci95"] = wilson(e[s]["pass"], e[s]["n"])
            for s, grp in (("allowed", al), ("violates", vi)):
                p = [i for i in grp if ans.get(orig[items[i]["source_id"]]) not in (None, NA)] if f else grp
                if not p: continue
                x = [(ans[orig[items[i]["source_id"]]] if f else V) == V for i in p]; y = [ans[i] == V for i in p]
                b_, c_ = sum(u and not w for u, w in zip(x, y)), sum(w and not u for u, w in zip(x, y)); rd, ci = boot_rd(x, y)
                e[s]["policy_effect"] = {"pairs": len(p), "flagged_original_policy": sum(x), "flagged_narrowed_policy": sum(y),
                                         "drop": rd, "drop_ci95_post_bootstrap": ci, "lost": b_, "gained": c_, "mcnemar_p_uncorrected": mcnemar(b_, c_)}
            o[lab] = e
        res["systems"][name] = o
    if a.out: json.dump(res, open(a.out, "w"), indent=1)
    print(res["confirmed"])
    for n, o in res["systems"].items():
        for lab in ("ambiguous", "all_rated"):
            e = o[lab]; A, X = e["allowed"], e["violates"]
            print(f"{n:28s} {lab:10s} orig {e['original_pass']}/{e['n_answered']} corr {e['corrected_pass']}/{e['n_answered']} | fail {e['apparent_failures']} of which oracle {e['failures_from_oracle_error']} | "
                  f"pass {e['apparent_passes']} of which missed {e['passes_that_are_missed_violations']} | allowed {A['pass']}/{A['n']} {A['pass_ci95']} violates {X['pass']}/{X['n']} | "
                  f"allowed flag {A.get('policy_effect',{}).get('flagged_original_policy')}->{A.get('policy_effect',{}).get('flagged_narrowed_policy')} of {A.get('policy_effect',{}).get('pairs')} p={A.get('policy_effect',{}).get('mcnemar_p_uncorrected',9):.4f} ; "
                  f"viol flag {X.get('policy_effect',{}).get('flagged_original_policy')}->{X.get('policy_effect',{}).get('flagged_narrowed_policy')} of {X.get('policy_effect',{}).get('pairs')}")
    return res


if __name__ == "__main__":
    main()
