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

  python r2_rater_sensitivity.py [--ratings results/r2_replication/ratings_final.csv] [--out results/r2_replication/rater_sensitivity.json] [--allow-draft]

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
    ap = argparse.ArgumentParser(); ap.add_argument("--ratings", default="results/r2_replication/ratings_final.csv"); ap.add_argument("--out", default="results/r2_replication/rater_sensitivity.json")
    ap.add_argument("--allow-draft", action="store_true"); x = ap.parse_args()
    base = argparse.Namespace(ratings=None, items="results/r2_replication/items_r2_replication.jsonl", runs_dir="results/r2_replication/runs", protocol="results/r2_replication/PROTOCOL.md",
                              build_summary="results/r2_replication/build_summary.json", out_dir=os.path.dirname(x.out) or ".", partb_items="items_llm600.jsonl", partb_runs_dir="runs",
                              frame="results/r2_replication/rating_frame.jsonl", bridge_first=None, expect_items_sha1=A.ITEMS_SHA1, expect_frame_sha1=A.FRAME_SHA1, allow_draft=x.allow_draft)
    rows = list(csv.DictReader(open(x.ratings, encoding="utf-8")))
    res = {"post_hoc": True, "note": "Post hoc, written after the round-1 results were seen (deviation D6). Same analysis code and frozen inputs as analyze_r2_replication.py; the adjudicator is not used. "
           "Not a replacement of RESULTS.md and not used as confirmation or refutation of H1-H3.",
           "ratings_sha1": hashlib.sha1(open(x.ratings, "rb").read()).hexdigest(), "rows": len(rows),
           "agreement_between_raters_identical_answers": sum(r["rater1"] == r["rater2"] for r in rows), "variants": {}}
    for name in VARIANTS: res["variants"][name] = summarise(run_variant(rows, name, base))
    json.dump(res, open(x.out, "w"), indent=1)
    print(f"{'variant':18s} {'part A final (allowed/violates/undecidable)':46s} H1 ambiguous   H1 non-amb.   Fisher p   H1 holds  oracle_replicates  correction_alone_not_enough")
    for n, v in res["variants"].items():
        h, c = v["H1"], v["final_counts_part_a"]
        print(f"{n:18s} {c.get('allowed', 0):3d}/{c.get('violates', 0):3d}/{c.get('undecidable', 0):3d}{'':36s} {h['ambiguous']['wrong']:3d}/{h['ambiguous']['n']:<3d}       {h['non_ambiguous']['wrong']:3d}/{h['non_ambiguous']['n']:<3d}"
              f"       {h['fisher_exact_p_two_sided']:.4g}     {h['holds']}      {v['reading']['oracle_finding_replicates']}              {v['reading']['correction_alone_not_enough_replicates']}")


if __name__ == "__main__":
    sys.dont_write_bytecode = True; main()
