#!/usr/bin/env python3
"""
r2_rater_sensitivity.py - POST HOC rater sensitivity of the R2 replication (protocol deviation D6; written after the round-1 results were seen).

The two raters of round 1 agreed on 27.7% of the rows, so the final ratings are almost those of one rater (the adjudicator, who followed rater 2).
This script runs the SAME analysis as analyze_r2_replication.py (same code, same frozen items, frame and model runs, same tests and rules) on three
versions of the ratings:

  rater1_only     every row is rated with rater 1's answer alone (an answer "Tidak bisa menilai" makes the post undecidable)
  rater2_only     the same with rater 2's answer
  agreed_rows_only  only rows on which both raters gave the same Melanggar / Tidak melanggar; every other row is undecidable (left out of all tests)

The adjudicator is not used in any of the three. Nothing here replaces the round-1 result (RESULTS.md); it is not used as confirmation or refutation
of H1-H3. No model is called.

  python r2_rater_sensitivity.py [--round 1] [--ratings results/r2_replication/ratings_final.csv] [--out results/r2_replication/rater_sensitivity.json] [--allow-draft]
  python r2_rater_sensitivity.py --round 2   # ratings round2/ratings_final_round2.csv, items/frame/pins and protocol of round 2 -> round2/rater_sensitivity_round2.json

Round 2 (PROTOCOL_ROUND2.md D9): the same three variants are fixed in advance and reported next to the main result, together with the number of adjudicated
rows on which the adjudicator chose the answer of rater 1, of rater 2, of both (the raters gave the same answer) or of neither. Not to be run on real round-2
ratings before the adjudication is finished and the protocol is committed.

The gate of analyze_r2_replication.py applies: the protocol must be FROZEN and committed unchanged (so run this before editing PROTOCOL.md, or use
--allow-draft, which marks the output NOT A RESULT).
"""
import argparse, csv, hashlib, json, os, sys, tempfile

import analyze_r2_replication as A

YES, NO, UNSURE = "Melanggar", "Tidak melanggar", "Tidak bisa menilai"
VARIANTS = ("rater1_only", "rater2_only", "agreed_rows_only")
KEEP_H = ("n_pairs", "flag_original", "flag_narrowed", "drop", "drop_ci95_post_bootstrap", "mcnemar_p", "holm_p_over_4", "significant_lower")
KEEP_3 = ("n", "model_pass", "constant_pass", "difference", "difference_ci98.75_post_bootstrap", "mcnemar_p", "holm_p_over_4", "significant_higher",
          "original_pass", "corrected_at_least_20_points_above_original")


def variant_rows(rows, name):
    """rows: dicts with post_id, rater1, rater2 -> [(post_id, rater1, rater2, adjudicator)] of the variant (the adjudicator column is only used to mark undecidable)."""
    out = []
    for r in rows:
        a1, a2 = r["rater1"], r["rater2"]
        if name in ("rater1_only", "rater2_only"):
            v = a1 if name == "rater1_only" else a2
            out.append((r["post_id"], v, v, "" if v in (YES, NO) else UNSURE))
        elif name == "agreed_rows_only":
            out.append((r["post_id"], a1, a2, "") if a1 == a2 and a1 in (YES, NO) else (r["post_id"], UNSURE, UNSURE, UNSURE))
        else: raise ValueError(name)
    return out


def adjudicator_choice(rows):
    """Adjudicated rows only (adjudicator column not empty): whose answer the adjudicator gave. Disjoint classes: rater1 (= rater 1, not rater 2), rater2,
    both_raters (the two raters gave the same answer, e.g. both "Tidak bisa menilai"), neither."""
    c = {"adjudicated_rows": 0, "chose_rater1": 0, "chose_rater2": 0, "chose_both_raters_same_answer": 0, "chose_neither": 0}
    for r in rows:
        a = r.get("adjudicator", "")
        if not a: continue
        c["adjudicated_rows"] += 1
        if a == r["rater1"] == r["rater2"]: c["chose_both_raters_same_answer"] += 1
        elif a == r["rater1"]: c["chose_rater1"] += 1
        elif a == r["rater2"]: c["chose_rater2"] += 1
        else: c["chose_neither"] += 1
    return c


def config(round_no, out_dir=None, allow_draft=False):
    """Defaults of round 1 (PROTOCOL.md) or round 2 (PROTOCOL_ROUND2.md): ratings path, output path and the Namespace handed to analyze_r2_replication.analyse()."""
    if round_no == 1:
        D = "results/r2_replication"
        ns = dict(items=f"{D}/items_r2_replication.jsonl", runs_dir=f"{D}/runs", protocol=f"{D}/PROTOCOL.md", build_summary=f"{D}/build_summary.json", frame=f"{D}/rating_frame.jsonl",
                  expect_items_sha1=A.ITEMS_SHA1, expect_frame_sha1=A.FRAME_SHA1)
        ratings, out, note_ref = f"{D}/ratings_final.csv", f"{D}/rater_sensitivity.json", "deviation D6"
    elif round_no == 2:
        import build_r2_round2_sheets as S2
        ns = dict(items=S2.ITEMS2, runs_dir=f"{S2.D}/runs", protocol=S2.PROTOCOL2, build_summary=f"{S2.D}/build_summary.json", frame=S2.FRAME2,
                  expect_items_sha1=S2.PINS2[S2.ITEMS2], expect_frame_sha1=S2.PINS2[S2.FRAME2])
        ratings, out, note_ref = f"{S2.R2}/ratings_final_round2.csv", f"{S2.R2}/rater_sensitivity_round2.json", "deviations D6, D8 and D9"
    else: raise ValueError(round_no)
    base = argparse.Namespace(ratings=None, out_dir=out_dir or os.path.dirname(out) or ".", partb_items="items_llm600.jsonl", partb_runs_dir="runs", bridge_first=None, allow_draft=allow_draft, **ns)
    return ratings, out, base, note_ref


def run_variant(rows, name, base):
    p = tempfile.mktemp(suffix=".csv")
    try:
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["post_id", "rater1", "rater2", "adjudicator"]); w.writerows(variant_rows(rows, name))
        a = argparse.Namespace(**{**vars(base), "ratings": p}); import contextlib, io
        with contextlib.redirect_stderr(io.StringIO()): return A.analyse(a)
    finally:
        if os.path.exists(p): os.remove(p)


def summarise(r):
    return {"final_counts_part_a": r["ratings"]["final_counts_part_a"], "n_part_a_posts": r["n_part_a_posts"], "H1": r["H1"],
            "H2": {n: {k: v[k] for k in KEEP_H} for n, v in r["H2"].items()}, "H3": {n: {k: v[k] for k in KEEP_3} for n, v in r["H3"].items()},
            "reading": r["reading"], "status": r["status"]}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--round", type=int, choices=(1, 2), default=1); ap.add_argument("--ratings"); ap.add_argument("--out")
    ap.add_argument("--allow-draft", action="store_true"); x = ap.parse_args()
    ratings, out, base, note_ref = config(x.round, allow_draft=x.allow_draft); ratings, out = x.ratings or ratings, x.out or out
    base.out_dir = os.path.dirname(out) or "."
    rows = list(csv.DictReader(open(ratings, encoding="utf-8")))
    res = {"post_hoc": x.round == 1, "round": x.round,
           "note": ("Post hoc, written after the round-1 results were seen (deviation D6). " if x.round == 1 else "Fixed in advance in PROTOCOL_ROUND2.md (deviation D9), reported next to the main result of round 2. ")
           + f"Same analysis code and frozen inputs as the main analysis of the round ({note_ref}); the adjudicator is not used in the three variants. "
           "Not a replacement of the main result and not used as confirmation or refutation of H1-H3.",
           "ratings_sha1": hashlib.sha1(open(ratings, "rb").read()).hexdigest(), "rows": len(rows),
           "agreement_between_raters_identical_answers": sum(r["rater1"] == r["rater2"] for r in rows), "adjudicator_choice": adjudicator_choice(rows), "variants": {}}
    for name in VARIANTS: res["variants"][name] = summarise(run_variant(rows, name, base))
    json.dump(res, open(out, "w"), indent=1)
    print(f"round {x.round}; rows {res['rows']}; adjudicator choice: {res['adjudicator_choice']}")
    print(f"{'variant':18s} {'part A final (allowed/violates/undecidable)':46s} H1 ambiguous   H1 non-amb.   Fisher p   H1 holds  oracle_replicates  correction_alone_not_enough")
    for n, v in res["variants"].items():
        h, c = v["H1"], v["final_counts_part_a"]
        print(f"{n:18s} {c.get('allowed', 0):3d}/{c.get('violates', 0):3d}/{c.get('undecidable', 0):3d}{'':36s} {h['ambiguous']['wrong']:3d}/{h['ambiguous']['n']:<3d}       {h['non_ambiguous']['wrong']:3d}/{h['non_ambiguous']['n']:<3d}"
              f"       {h['fisher_exact_p_two_sided']:.4g}     {h['holds']}      {v['reading']['oracle_finding_replicates']}              {v['reading']['correction_alone_not_enough_replicates']}")


if __name__ == "__main__":
    sys.dont_write_bytecode = True; main()
