#!/usr/bin/env python3
"""
analyze_r2_round2.py - analysis of round 2 of the R2 replication rating (protocol results/r2_replication/PROTOCOL_ROUND2.md, section 7). No model is called.

  python analyze_r2_round2.py [--ratings results/r2_replication/round2/ratings_final_round2.csv] [--out-dir results/r2_replication/round2] [--allow-draft]

It runs analyse() of analyze_r2_replication.py unchanged (same tests, rules and model responses as PROTOCOL.md) on the 200 offensive part A posts and the
30 bridge posts of round 2 (frame rating_frame_round2.jsonl, items items_r2_round2_offensive.jsonl; both SHA-1 are pinned). Gate: PROTOCOL_ROUND2.md must be
FROZEN and committed unchanged (--allow-draft marks the output NOT A RESULT).

Round 2 is the primary analysis only if the agreement of the two raters before adjudication on the 230 rows is at least 0.60 as Cohen's kappa or as Gwet's
AC1. Otherwise it is reported next to round 1 and neither round is the primary analysis. Both rounds are always reported, in the direction they point.
Writes analysis_round2.json and RESULTS_ROUND2.md (with a table of both rounds read from round 1's analysis.json).
"""
import argparse, json, os

import analyze_r2_replication as A
import build_r2_round2_sheets as S

R1_JSON = "results/r2_replication/analysis.json"


def primary_criterion(agreement):
    k, g = agreement.get("cohen_kappa"), agreement.get("gwet_ac1")
    ok = bool((k is not None and k >= S.PRIMARY_MIN) or (g is not None and g >= S.PRIMARY_MIN))
    return {"rule": f"Cohen's kappa >= {S.PRIMARY_MIN} or Gwet's AC1 >= {S.PRIMARY_MIN} on the {agreement['n']} rows before adjudication", "cohen_kappa": k, "gwet_ac1": g,
            "percent_agreement": agreement.get("percent_agreement"), "met": ok}


def both_rounds_table(r1, r2):
    L = ["## Round 1 and round 2 side by side", "", "| | Round 1 | Round 2 |", "|---|---|---|"]
    def h1(r): h = r["H1"]; return f"{h['ambiguous']['wrong']}/{h['ambiguous']['n']} vs {h['non_ambiguous']['wrong']}/{h['non_ambiguous']['n']}, Fisher p = {h['fisher_exact_p_two_sided']:.4g}, holds: {h['holds']}"
    ag = lambda r: r["ratings"]["agreement_before_adjudication"]
    L += [f"| rater agreement before adjudication | {ag(r1)['percent_agreement']} (kappa {ag(r1)['cohen_kappa']}, AC1 {ag(r1)['gwet_ac1']}), n = {ag(r1)['n']} | {ag(r2)['percent_agreement']} (kappa {ag(r2)['cohen_kappa']}, AC1 {ag(r2)['gwet_ac1']}), n = {ag(r2)['n']} |",
          f"| final ratings, offensive and other part A posts | {r1['ratings']['final_counts_part_a']} | {r2['ratings']['final_counts_part_a']} |", f"| H1 wrong verdict, ambiguous vs non-ambiguous | {h1(r1)} | {h1(r2)} |"]
    for n in A.DECIDING:
        e1, e2, g1, g2 = r1["H2"][n], r2["H2"][n], r1["H3"][n], r2["H3"][n]
        L.append(f"| {n}: H2 drop [95% CI] / H3 corrected minus constant [98.75% CI] | {e1['drop']} {e1['drop_ci95_post_bootstrap']} / {g1['difference']} {g1['difference_ci98.75_post_bootstrap']} "
                 f"| {e2['drop']} {e2['drop_ci95_post_bootstrap']} / {g2['difference']} {g2['difference_ci98.75_post_bootstrap']} |")
    L += [f"| oracle finding replicates (section 7) | {r1['reading']['oracle_finding_replicates']} | {r2['reading']['oracle_finding_replicates']} |",
          f"| correction alone not enough replicates (section 7) | {r1['reading']['correction_alone_not_enough_replicates']} | {r2['reading']['correction_alone_not_enough_replicates']} |", ""]
    return L


def participation_lines(ratings_path):
    """Deviation D7: the answers to 'did you take part in round 1' are reported as given (read from the participation file next to the ratings)."""
    pp = os.path.splitext(ratings_path)[0] + "_participation.json"
    if not os.path.exists(pp): return []
    pr = json.load(open(pp))["prior_participation_round1"]
    return [f"> Answers to *did you take part in round 1*: rater 1 = {pr['rater1']}, rater 2 = {pr['rater2']}, adjudicator = {pr['adjudicator']} (deviation D7 of `PROTOCOL_ROUND2.md`: \"Ya\" was allowed and recorded)."]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ratings", default=f"{S.R2}/ratings_final_round2.csv"); ap.add_argument("--out-dir", default=S.R2)
    ap.add_argument("--protocol", default=S.PROTOCOL2); ap.add_argument("--round1-json", default=R1_JSON); ap.add_argument("--allow-draft", action="store_true"); x = ap.parse_args()
    a = argparse.Namespace(ratings=x.ratings, items=S.ITEMS2, runs_dir=f"{S.D}/runs", protocol=x.protocol, build_summary=f"{S.D}/build_summary.json", out_dir=x.out_dir,
                           partb_items="items_llm600.jsonl", partb_runs_dir="runs", frame=S.FRAME2, bridge_first=None, expect_items_sha1=S.PINS2[S.ITEMS2],
                           expect_frame_sha1=S.PINS2[S.FRAME2], allow_draft=x.allow_draft)
    r = A.analyse(a); crit = primary_criterion(r["ratings"]["agreement_before_adjudication"])
    r["round2"] = {"primary_analysis_criterion": crit, "status": "PRIMARY analysis" if crit["met"] else "reported next to round 1; neither round is the primary analysis"}
    os.makedirs(x.out_dir, exist_ok=True); json.dump(r, open(os.path.join(x.out_dir, "analysis_round2.json"), "w"), indent=1)
    body = A.render(r).split("\n", 1)[1]
    head = ["# R2 replication, round 2: results", "", f"> Round 2 status: **{r['round2']['status']}**. Criterion: {crit['rule']}; kappa {crit['cohen_kappa']}, AC1 {crit['gwet_ac1']}, met: {crit['met']}.",
            "> Round 1 is in `RESULTS.md` and is always reported next to this round, whatever direction it points.", *participation_lines(x.ratings), ""]
    r1 = json.load(open(x.round1_json)); md = "\n".join(head) + body + "\n" + "\n".join(both_rounds_table(r1, r))
    open(os.path.join(x.out_dir, "RESULTS_ROUND2.md"), "w").write(md); print(md)


if __name__ == "__main__":
    main()
