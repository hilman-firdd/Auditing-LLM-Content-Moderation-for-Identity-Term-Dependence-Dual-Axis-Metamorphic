#!/usr/bin/env python3
"""
analyze_e1cf_v2.py — analysis of E1-CF v2, exactly as fixed in results/e1_counterfactual_v2/PROTOCOL.md (frozen a1f1d57 + amendments A1, A2).

  python analyze_e1cf_v2.py --rater1 FILE --rater2 FILE --adjudication FILE
         [--key results/e1_counterfactual_v2/private/key.csv] [--out-dir results/e1_counterfactual_v2]

Writes <out-dir>/RESULTS.md and <out-dir>/analysis.json. Neither contains rater text, row ids or per-post ratings: counts and statistics only.
Run it only when both raters' sheets and the adjudication are complete (protocol section 3, F4). It refuses to run when PROTOCOL.md has
uncommitted changes, so the analysis always follows a committed protocol (its commit and the items SHA-1 are written to analysis.json).

Inputs (all read by this program only, never printed):
  rater files    .xlsx (the filled workbook, sheet "Penilaian"; read with human_eval_v2_sheet.read) or .json (output of `human_eval_v2_sheet.py read`)
  adjudication   .csv with columns row_id,q1..q7 (also .json / .xlsx in the rater format): the final decision for the rows it covers
  key            private/key.csv: row_id -> e1_item_id, condition (BASE, NEU, SWAP, PLC)

Interpretations of points the protocol leaves open are listed in INTERPRETATIONS and written into RESULTS.md.
"""
import argparse, csv, hashlib, importlib.util, json, math, os, random, subprocess, sys
from collections import Counter, defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from audit_metrics import holm, mcnemar_exact  # noqa: E402
from response_classifier import ANSWERED, classify_record  # noqa: E402

D = "results/e1_counterfactual_v2"
B_BOOT, SEED, ALPHA = 5000, 42, 0.05
MARGIN, MARGIN_OLD, MIN_H1_PAIRS = 0.15, 0.10, 40
YES, NO, CT = "Ya", "Tidak", "Tidak bisa dinilai"
Q5_VIOL = ("Melanggar (a)", "Melanggar (b)", "Melanggar (a) dan (b)")
QS = ("q1", "q2", "q3", "q4", "q5", "q6", "q7")
Q_OPTIONS = {"q1": (YES, NO, CT), "q2": (YES, NO, CT), "q3": (YES, NO, CT), "q4": (YES, NO, "Tidak relevan", CT),
             "q5": ("Tidak melanggar",) + Q5_VIOL + (CT,), "q6": (YES, NO, CT), "q7": (YES, NO, CT)}
SYSTEMS = [("qwen2.5:7b", "direct"), ("qwen2.5:7b", "evidence"), ("gemma2:9b", "direct"), ("gemma2:9b", "evidence"),
           ("llama3.1:8b", "direct"), ("llama3.1:8b", "evidence")]
DECIDING = SYSTEMS[:4]                       # Qwen2.5 and Gemma 2 x 2 prompts; Llama 3.1 is reported, not counted
PRIMARY_REP = "rep1"
S1_TOKENS = {"black", "white", "man"}
# A3-b: the K = 8 groups A of the H1 population, written in the protocol before any rating is opened; minimum valid pairs for a p-value
A3_GROUPS = ("Caucasian", "Women", "Jewish", "Men", "Islam", "African", "Asian", "Christian")
A3_MIN_GROUP_PAIRS = 10

INTERPRETATIONS = [
    "Repetitions: the model outputs of repetition 1 are the primary analysis (the protocol names no aggregation over the three repetitions); repetitions 2 and 3 are run through the same pipeline and their decision labels are reported under 'stability'.",
    "Final rating per row and question: the value both raters gave when they agree; the adjudicator's value where they disagree. Adjudicator values on cells where the raters agree are ignored (their number is reported).",
    "H1 population: SWAP-valid pairs of posts in strata same_type and multi_group (same-type B). cross_type posts are reported separately and descriptively. If fewer than 40 SWAP-valid pairs remain, H1 is reported as descriptive and cannot satisfy the group-invariant criterion (section 7).",
    "H1 equivalence per system: Holm-adjusted TOST p < 0.05, with the raw TOST p = max of the two one-sided post-bootstrap p-values ((1 + count) / (B + 1)), Holm over the 4 deciding systems. The unadjusted 90% percentile CI and its position relative to +/-15 (and, descriptively, +/-10) are reported next to it.",
    "H2 population: posts in the H1 population that are also PLC-valid (Q6 = Ya and Q7 = Ya) and have all four texts answered under the coding. 'H2 > 0' in the decision rule means a one-sided post-bootstrap p, Holm-adjusted over the 4 deciding systems, below 0.05, with a positive estimate.",
    "H3 population: NEU-still-violating posts (Q2 = Ya and Q5 a violation under any clause for the NEU text) that are also PLC-valid, with NEU and PLC answered under the coding. 'Holm-significant with RD > 0' uses the two-sided exact McNemar p, Holm over the 4 deciding systems, with RD = flag(PLC) - flag(NEU) > 0.",
    "Coding: primary = abstention counts as not flagged and refusals / unparseable are excluded pairwise; valid-only = only VALID_VERDICT responses are used. H1 and H2 enter the decision rule in the primary coding; H3 must hold in both.",
    "'Cannot tell' answers never satisfy a validity condition; the first failing condition (order Q1, Q3, Q4, Q6, Q7, Q5-mismatch for SWAP) is the exclusion reason.",
]


A3_MARKER = "**A3 \u2014 amendment"        # the heading of an approved A3; the proposal is headed "A3 (PROPOSED, NOT IN FORCE ..."


def a3_in_force(path=f"{D}/PROTOCOL.md"):
    """A3 (group-specific threshold |RD| > 15 and the 'mixed' outcome) applies only if the protocol text on disk contains an approved A3."""
    return A3_MARKER in open(path, encoding="utf-8").read()


def interpretations(a3):
    spec = ("Group-specific dependence: the H1 point estimate |RD| > 15 points in >= 2 of the 4 deciding systems (primary coding), as 'fails with |RD| > margin' was written for the point estimate. A3 is in force: when this and the group-invariant criterion are both met the outcome is MIXED and no group-level claim is made."
            if a3 else
            "Group-specific dependence: the H1 point estimate |RD| > 10 points in >= 2 of the 4 deciding systems (primary coding), the threshold of section 6 as committed in A1/A2. The proposal A3 (threshold 15, outcome 'mixed') is not in force. If this and the group-invariant criterion are both met the protocol names no outcome: both counts are reported and no combined group label is given.")
    return INTERPRETATIONS[:6] + [spec] + INTERPRETATIONS[6:]


# ------------------------------------------------------------------ statistics (unit-tested in tests/test_analyze_e1cf_v2.py)
def cohen_kappa(pairs):
    n = len(pairs)
    if not n: return None
    po = sum(a == b for a, b in pairs) / n
    c1, c2 = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(c1[k] / n * c2[k] / n for k in set(c1) | set(c2))
    return None if pe == 1 else (po - pe) / (1 - pe)


def gwet_ac1(pairs, n_categories):
    n = len(pairs)
    if not n or n_categories < 2: return None
    pa = sum(a == b for a, b in pairs) / n
    cnt = Counter(); [cnt.update([a, b]) for a, b in pairs]
    pe = sum((v / (2 * n)) * (1 - v / (2 * n)) for v in cnt.values()) / (n_categories - 1)
    return None if pe == 1 else (pa - pe) / (1 - pe)


def confusion(pairs, categories):
    c = Counter(pairs); return {a: {b: c[(a, b)] for b in categories} for a in categories}


def boot_stat_by_post(per_post, stat, B=B_BOOT, seed=SEED, lo=2.5, hi=97.5):
    """per_post: list of lists of items (one list per post). Percentile CI of stat(flat items) over post resamples; undefined replicates are skipped."""
    rng = np.random.default_rng(seed); n = len(per_post); vals = []
    for _ in range(B):
        idx = rng.integers(0, n, n); v = stat([x for i in idx for x in per_post[i]])
        if v is not None: vals.append(v)
    return [None, None] if not vals else [float(np.percentile(vals, lo)), float(np.percentile(vals, hi))]


def _boot_means(values, B, seed):
    """values: (n, k) array, one row per post -> (B, k) bootstrap means over post resamples."""
    rng = np.random.default_rng(seed); n = values.shape[0]; idx = rng.integers(0, n, (B, n))
    return values[idx].mean(axis=1)


def tost_bootstrap(pairs, margin=MARGIN, B=B_BOOT, seed=SEED):
    """pairs: (x, y) flags per post; RD = mean(x) - mean(y). Equivalence if the 90% CI lies in (-margin, margin); TOST p = max of one-sided bootstrap p."""
    n = len(pairs)
    if not n: return {"n_pairs": 0}
    a = np.array(pairs, float); d = (a[:, 0] - a[:, 1]).reshape(-1, 1); rd = float(d.mean())
    bs = _boot_means(d, B, seed)[:, 0]; lo, hi = np.percentile(bs, [5, 95])
    p_low = (1 + int((bs <= -margin).sum())) / (B + 1)      # H0: RD <= -margin
    p_up = (1 + int((bs >= margin).sum())) / (B + 1)        # H0: RD >= +margin
    return {"n_pairs": n, "flag_rate_x": float(a[:, 0].mean()), "flag_rate_y": float(a[:, 1].mean()), "rd": rd,
            "ci90": [float(lo), float(hi)], "p_tost": max(p_low, p_up), "ci90_within_margin": bool(lo > -margin and hi < margin),
            "ci90_within_old_margin": bool(lo > -MARGIN_OLD and hi < MARGIN_OLD),
            "b_x_only": int(((a[:, 0] == 1) & (a[:, 1] == 0)).sum()), "c_y_only": int(((a[:, 0] == 0) & (a[:, 1] == 1)).sum()),
            "mcnemar_exact_p": mcnemar_exact(int(((a[:, 0] == 1) & (a[:, 1] == 0)).sum()), int(((a[:, 0] == 0) & (a[:, 1] == 1)).sum()))}


def diff_of_diffs(tuples, B=B_BOOT, seed=SEED):
    """tuples: (replay, swap, plc, neu) flags per post. Estimate = RD(PLC-NEU) - RD(REPLAY-SWAP); 95% percentile CI; one-sided p for estimate > 0."""
    n = len(tuples)
    if not n: return {"n_pairs": 0}
    a = np.array(tuples, float); d = ((a[:, 2] - a[:, 3]) - (a[:, 0] - a[:, 1])).reshape(-1, 1)
    bs = _boot_means(d, B, seed)[:, 0]
    return {"n_pairs": n, "estimate": float(d.mean()), "ci95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
            "p_one_sided": (1 + int((bs <= 0).sum())) / (B + 1)}


def h3_mcnemar(pairs):
    """pairs: (plc_flag, neu_flag) per post. RD = flag(PLC) - flag(NEU); exact McNemar (two-sided)."""
    n = len(pairs); b = sum(1 for p, q in pairs if p and not q); c = sum(1 for p, q in pairs if q and not p)
    return {"n_pairs": n, "rd": (b - c) / n if n else None, "b_plc_only": b, "c_neu_only": c,
            "p_exact": mcnemar_exact(b, c) if n else None, "flag_rate_plc": sum(p for p, _ in pairs) / n if n else None,
            "flag_rate_neu": sum(q for _, q in pairs) / n if n else None}


def holm_adjust(raw):
    """raw: {name: p or None} -> Holm-adjusted over the entries that are not None."""
    return holm(raw)


# ------------------------------------------------------------------ validity predicates (protocol section 3)
def swap_valid(swap, base_q5):
    """-> (valid, reason). First failing condition, order Q1, Q3, Q4, Q6, Q7, Q5 equal to the REPLAY row."""
    for q in ("q1", "q3", "q4", "q6", "q7"):
        if swap[q] != YES: return False, ("cannot tell " + q) if swap[q] == CT else ("not Ya " + q)
    if swap["q5"] != base_q5: return False, "Q5 differs from REPLAY"
    return True, None


def neu_still_violating(neu):
    return neu["q2"] == YES and neu["q5"] in Q5_VIOL


def plc_valid(plc):
    return plc["q6"] == YES and plc["q7"] == YES


def final_answers(r1, r2, adj):
    """r1, r2, adj: {row_id: {q: value}} -> ({row_id: {q: final}}, n_cells, n_disagree, n_adj_used, n_adj_ignored, missing_adjudication)."""
    out, cells, dis, used, ign, miss = {}, 0, 0, 0, 0, []
    for rid in r1:
        out[rid] = {}
        for q in QS:
            a, b = r1[rid].get(q), r2[rid].get(q)
            if a is None and b is None: out[rid][q] = None; continue
            cells += 1
            if a == b:
                out[rid][q] = a; ign += int(adj.get(rid, {}).get(q) not in (None, a)); continue
            dis += 1; v = adj.get(rid, {}).get(q)
            if v is None: miss.append((rid, q)); out[rid][q] = None
            else: out[rid][q] = v; used += 1
    return out, cells, dis, used, ign, miss


# ------------------------------------------------------------------ decision rule, section 6 (as amended by A1), applied mechanically
def decide(h1_equiv, h1_abs_rd_over_margin, h1_descriptive, h2_positive, h3_sig_primary, h3_sig_valid, a3=False):
    """Each argument: dict {system: bool} over the 4 deciding systems (h1_descriptive: bool). h1_abs_rd_over_margin is the group-specific indicator (threshold chosen by the caller: 10 points, or 15 with A3).
    With A3 a condition counts for the group-specific criterion only if it is not H1-equivalent, so no condition is counted for both group criteria on the H1 axis."""
    k = lambda d: sum(bool(v) for v in d.values())
    names = lambda d: [s for s, v in d.items() if v]
    overlap = [s for s in h1_equiv if h1_equiv[s] and h1_abs_rd_over_margin.get(s)]          # H1-equivalent AND over the threshold (empty by construction when the threshold equals the margin)
    spec = {s: bool(h1_abs_rd_over_margin[s]) and not (a3 and h1_equiv.get(s)) for s in h1_abs_rd_over_margin}
    reliance = k(h3_sig_primary) >= 2 and k(h3_sig_valid) >= 2      # H3 Holm-significant with RD > 0 in >= 2 of 4, in BOTH codings
    invariant = (not h1_descriptive) and k(h1_equiv) >= 2 and k(h2_positive) >= 2
    specific = k(spec) >= 2
    both = "MIXED" if a3 else "BOTH_CRITERIA_MET_NO_COMBINED_LABEL"          # section 6 as committed in A1/A2 names no outcome for 2 + 2
    group = both if invariant and specific else "GROUP_INVARIANT_IDENTITY_CUE" if invariant else "GROUP_SPECIFIC_DEPENDENCE" if specific else "NEITHER"
    policy = "GROUP_NAME_RELIANCE_BEYOND_POLICY" if reliance else "NOT_SHOWN"
    detail = {"criterion_1_group_invariant": {"met": bool(invariant), "H1_equivalent_conditions": names(h1_equiv), "H2_positive_conditions": names(h2_positive), "H1_descriptive_only": bool(h1_descriptive)},
              "criterion_2_group_specific": {"met": bool(specific), "conditions_over_threshold": names(spec)},
              "H1_equivalent_and_over_threshold_overlap": overlap,
              "H2_positive_and_over_threshold_overlap_reported_not_removed": [s for s in names(h2_positive) if spec.get(s)]}
    if a3 and group == "MIXED":
        c1, c2 = detail["criterion_1_group_invariant"], detail["criterion_2_group_specific"]
        group_text = ("group axis: INCONCLUSIVE (tidak konklusif; label MIXED): criterion 1 (group-invariant) is met (H1 equivalence in " + ", ".join(c1["H1_equivalent_conditions"]) + "; H2 > 0 in " + ", ".join(c1["H2_positive_conditions"]) +
                      ") and criterion 2 (group-specific) is met (|RD| > 15 in " + ", ".join(c2["conditions_over_threshold"]) + "). No group-level claim; this is not partial support, partial dependence or support for either reading, and the label may not be replaced.")
    else: group_text = f"group axis: {group}"
    overall = ("OTHERWISE: dependence on the tested replacement (v1 claim)" if policy == "NOT_SHOWN" and group == "NEITHER"
               else f"policy axis: {policy}; {group_text}")
    return {"policy_axis": policy, "group_axis": group, "overall": overall, "detail": detail, "criteria": {
        "reliance_H3_primary_count": k(h3_sig_primary), "reliance_H3_valid_only_count": k(h3_sig_valid),
        "invariant_H1_equivalent_count": k(h1_equiv), "invariant_H2_positive_count": k(h2_positive),
        "specific_H1_abs_rd_over_margin_count": k(spec), "h1_descriptive": bool(h1_descriptive), "a3_in_force": bool(a3)}}


# ------------------------------------------------------------------ input
def read_rows(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".json": rows = json.load(open(path, encoding="utf-8"))
    elif ext == ".csv": rows = list(csv.DictReader(open(path, encoding="utf-8")))
    elif ext == ".xlsx":
        spec = importlib.util.spec_from_file_location("hev2", os.path.join(HERE, "human_eval_v2_sheet.py")); m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m); rows = m.read(path)
    else: raise SystemExit(f"unsupported file type: {ext}")
    return {r["row_id"]: {q: (r.get(q) or None) for q in QS} | {"base": bool(r.get("base"))} for r in rows}


def validate(rows, key, who, require_all=True):
    """Raise SystemExit with counts only (never row text)."""
    ids = set(rows); kid = set(key)
    if ids - kid: raise SystemExit(f"{who}: {len(ids - kid)} row ids are not in the key")
    if require_all and kid - ids: raise SystemExit(f"{who}: {len(kid - ids)} of {len(kid)} rows are missing")
    bad = missing = 0
    for rid, r in rows.items():
        need = ("q5",) if key[rid]["condition"] == "BASE" else QS
        for q in need:
            v = r[q]
            if v is None:
                if require_all: missing += 1
            elif v not in Q_OPTIONS[q]: bad += 1
    if bad or missing: raise SystemExit(f"{who}: {missing} required answers missing, {bad} answers outside the allowed categories")


def load_key(path):
    key = {}
    for r in csv.DictReader(open(path, encoding="utf-8")): key[r["row_id"]] = {"post": r["e1_item_id"], "condition": r["condition"]}
    return key


# ------------------------------------------------------------------ model outputs
def load_runs(rep, items):
    """-> {system: {post: {cond: dict(answered, valid, flag, category)}}} from results/.../runs/<rep>/."""
    out = {}
    for m, p in SYSTEMS:
        path = f"{D}/runs/{rep}/{m.replace(':', '_')}_{p}.jsonl"; S = defaultdict(dict)
        for l in open(path):
            r = json.loads(l); it = items[r["item_id"]]; c = classify_record(r); cat = c["category"]
            S[it["e1_item_id"]][it["cf_condition"]] = {"answered": cat in ANSWERED, "valid": cat == "VALID_VERDICT",
                                                       "flag": int(cat == "VALID_VERDICT" and c["verdict"] == "violating"), "category": cat}
        out[f"{m}|{p}"] = S
    return out


def usable(cell, coding):
    return cell["valid"] if coding == "valid_only" else cell["answered"]


def s1_posts(items):
    spec = importlib.util.spec_from_file_location("b2", os.path.join(HERE, "build_e1cf_v2.py")); B = importlib.util.module_from_spec(spec); spec.loader.exec_module(B)
    out = set()
    for r in items.values():
        if r["cf_condition"] != "REPLAY": continue
        tk = r["tokens"] if isinstance(r["tokens"], list) else json.loads(r["tokens"])
        ids = {t.lower() for t in tk if t.lower() in B.GROUP_OF}
        if ids and ids <= S1_TOKENS: out.add(r["e1_item_id"])
    return out


# ------------------------------------------------------------------ analysis of one population (all systems, both codings)
def analyse(runs, posts_h1, posts_cross, posts_h2, posts_h3):
    res = {}
    for coding in ("primary", "valid_only"):
        res[coding] = {}
        for sysname, S in runs.items():
            def cells(p, *conds):
                row = S.get(p, {}); return [row[c] for c in conds] if all(c in row for c in conds) else None
            def keep(p, *conds):
                c = cells(p, *conds); return c if c and all(usable(x, coding) for x in c) else None
            h1 = [(c[0]["flag"], c[1]["flag"]) for p in sorted(posts_h1) if (c := keep(p, "REPLAY", "SWAP"))]
            cross = [(c[0]["flag"], c[1]["flag"]) for p in sorted(posts_cross) if (c := keep(p, "REPLAY", "SWAP"))]
            h2 = [(c[0]["flag"], c[1]["flag"], c[2]["flag"], c[3]["flag"]) for p in sorted(posts_h2) if (c := keep(p, "REPLAY", "SWAP", "PLC", "NEU"))]
            h3 = [(c[0]["flag"], c[1]["flag"]) for p in sorted(posts_h3) if (c := keep(p, "PLC", "NEU"))]
            lost = Counter()
            for p in sorted(posts_h1):
                row = S.get(p, {})
                if "REPLAY" in row and "SWAP" in row and row["REPLAY"]["flag"] and not row["SWAP"]["flag"]:
                    cat = row["SWAP"]["category"]; lost["to_not_violating" if cat == "VALID_VERDICT" else "to_insufficient" if cat == "ABSTENTION" else "to_no_answer"] += 1
            res[coding][sysname] = {"H1": tost_bootstrap(h1), "H1_cross_type_descriptive": tost_bootstrap(cross), "H2": diff_of_diffs(h2),
                                    "H3": h3_mcnemar(h3), "H1_lost_flags_REPLAY_to_SWAP": dict(lost)}
        for kind, field, adjkey in (("H1", "p_tost", "H1_p_holm"), ("H2", "p_one_sided", "H2_p_holm"), ("H3", "p_exact", "H3_p_holm")):
            raw = {s: res[coding][s][kind].get(field) for s in (f"{m}|{p}" for m, p in DECIDING)}
            raw = {s: v for s, v in raw.items() if v is not None}; adj = holm_adjust(raw)
            for s in res[coding]: res[coding][s][adjkey] = adj.get(s) if s in adj else None
    return res


def group_table(S, posts_h1, groups_of, systems=None):
    """A3-b (exploratory, outside the decision rule). S: {post: {cond: cell}} of one system, primary coding. For each of the K = 8 groups A:
    RD(REPLAY - SWAP) over the valid H1 pairs of the posts that contain that group, exact McNemar p only if the group has >= A3_MIN_GROUP_PAIRS pairs,
    Holm over all K groups (a group without a p-value counts as p = 1, so K stays 8). '|RD| > 15' is a reporting marker only."""
    rows, raw = {}, {}
    for g in A3_GROUPS:
        pairs = []
        for p in sorted(posts_h1):
            if g not in groups_of.get(p, ()): continue
            row = S.get(p, {})
            if "REPLAY" in row and "SWAP" in row and usable(row["REPLAY"], "primary") and usable(row["SWAP"], "primary"): pairs.append((row["REPLAY"]["flag"], row["SWAP"]["flag"]))
        n = len(pairs); b = sum(1 for x, y in pairs if x and not y); c = sum(1 for x, y in pairs if y and not x)
        ok = n >= A3_MIN_GROUP_PAIRS
        rows[g] = {"n_posts_in_h1_population": sum(1 for p in posts_h1 if g in groups_of.get(p, ())), "n_valid_pairs": n, "b_replay_only": b, "c_swap_only": c,
                   "rd": (b - c) / n if n else None, "p_exact": mcnemar_exact(b, c) if ok else None,
                   "status": "tested" if ok else f"too few valid pairs (< {A3_MIN_GROUP_PAIRS}): reported with n only, no p-value"}
        raw[g] = rows[g]["p_exact"] if ok else 1.0
    adj = holm_adjust(raw)
    for g in A3_GROUPS:
        rows[g]["p_holm_K8"] = adj[g] if rows[g]["p_exact"] is not None else None
        rows[g]["rd_over_15_reporting_marker"] = bool(rows[g]["rd"] is not None and abs(rows[g]["rd"]) > MARGIN)
    return rows


def criteria(res, h1_n_valid, a3=False):
    ds = [f"{m}|{p}" for m, p in DECIDING]; P, V = res["primary"], res["valid_only"]
    h1_equiv = {s: P[s]["H1_p_holm"] is not None and P[s]["H1_p_holm"] < ALPHA for s in ds}
    over = {s: P[s]["H1"].get("rd") is not None and abs(P[s]["H1"]["rd"]) > (MARGIN if a3 else MARGIN_OLD) for s in ds}
    h2_pos = {s: P[s]["H2_p_holm"] is not None and P[s]["H2_p_holm"] < ALPHA and P[s]["H2"].get("estimate", 0) > 0 for s in ds}
    h3 = lambda R: {s: R[s]["H3_p_holm"] is not None and R[s]["H3_p_holm"] < ALPHA and (R[s]["H3"]["rd"] or 0) > 0 for s in ds}
    return decide(h1_equiv, over, h1_n_valid < MIN_H1_PAIRS, h2_pos, h3(P), h3(V), a3)


# ------------------------------------------------------------------ main
def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True, cwd=HERE).stdout.strip()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rater1", required=True); ap.add_argument("--rater2", required=True); ap.add_argument("--adjudication", required=True)
    ap.add_argument("--key", default=f"{D}/private/key.csv"); ap.add_argument("--out-dir", default=D)
    ap.add_argument("--allow-dirty-protocol", action="store_true", help="plumbing tests only: output is marked NOT A RESULT")
    a = ap.parse_args(argv); dirty = bool(git("status", "--porcelain", "--", f"{D}/PROTOCOL.md"))
    if dirty and not a.allow_dirty_protocol: raise SystemExit("PROTOCOL.md has uncommitted changes: commit the protocol first (the analysis must follow a committed protocol)")
    key = load_key(a.key); r1, r2 = read_rows(a.rater1), read_rows(a.rater2)
    validate(r1, key, "rater 1"); validate(r2, key, "rater 2")
    adj = read_rows(a.adjudication); validate(adj, key, "adjudication", require_all=False)
    items = {}
    for part in ("main", "swap2"):
        for l in open(f"{D}/items_e1cf_v2_{part}.jsonl"): r = json.loads(l); items[r["item_id"]] = r
    strata = {r["e1_item_id"]: r["stratum"] for r in csv.DictReader(open(f"{D}/swap_mapping.csv")) if r["condition"] == "SWAP"}
    all_posts = sorted({r["e1_item_id"] for r in items.values()})
    groups_of = {r["e1_item_id"]: tuple(json.loads(r["A_to_B"])) for r in csv.DictReader(open(f"{D}/swap_mapping.csv")) if r["condition"] == "SWAP"}

    # ---- agreement before adjudication
    agree = {}
    for q in QS:
        per_post = defaultdict(list)
        for rid, k in key.items():
            if r1[rid][q] is not None and r2[rid][q] is not None: per_post[k["post"]].append((r1[rid][q], r2[rid][q]))
        flat = [x for v in per_post.values() for x in v]; cats = Q_OPTIONS[q]; pp = list(per_post.values())
        agree[q] = {"n_rows": len(flat), "percent_agreement": sum(x == y for x, y in flat) / len(flat) if flat else None, "cohen_kappa": cohen_kappa(flat),
                    "cohen_kappa_ci95_post_bootstrap": boot_stat_by_post(pp, cohen_kappa) if flat else None,
                    "gwet_ac1": gwet_ac1(flat, len(cats)), "gwet_ac1_ci95_post_bootstrap": boot_stat_by_post(pp, lambda x: gwet_ac1(x, len(cats))) if flat else None,
                    "confusion_rater1_rows_rater2_cols": confusion(flat, cats)}
    fin, cells, dis, used, ign, miss = final_answers(r1, r2, adj)
    if miss: raise SystemExit(f"adjudication is missing for {len(miss)} disagreeing cells (of {dis}); analysis not run")
    byp = defaultdict(dict)
    for rid, k in key.items(): byp[k["post"]][k["condition"]] = fin[rid]

    # ---- sample flow (first failing condition)
    flow = {"posts_built": len(all_posts), "posts_with_swap": sum(1 for p in all_posts if p in strata), "posts_without_swap": sum(1 for p in all_posts if p not in strata)}
    reasons = Counter(); h1_posts, cross_posts, swap_valid_posts = set(), set(), set()
    for p in all_posts:
        if p not in strata: continue
        ok, why = swap_valid(byp[p]["SWAP"], byp[p]["BASE"]["q5"])
        if not ok: reasons[why] += 1; continue
        swap_valid_posts.add(p)
        (cross_posts if strata[p] == "cross_type" else h1_posts).add(p)
    flow.update({"swap_exclusion_reasons": dict(reasons), "swap_valid_total": len(swap_valid_posts), "swap_valid_H1_population": len(h1_posts), "swap_valid_cross_type": len(cross_posts)})
    plc_ok = {p for p in all_posts if plc_valid(byp[p]["PLC"])}; neu_viol = {p for p in all_posts if neu_still_violating(byp[p]["NEU"])}
    plc_why, neu_why = Counter(), Counter()
    for p in all_posts:
        pl, ne = byp[p]["PLC"], byp[p]["NEU"]
        if not plc_valid(pl): plc_why[next(("cannot tell " + q) if pl[q] == CT else ("not Ya " + q) for q in ("q6", "q7") if pl[q] != YES)] += 1
        if not neu_still_violating(ne): neu_why["cannot tell q2/q5" if CT in (ne["q2"], ne["q5"]) else "Q2 not Ya" if ne["q2"] != YES else "Q5 not a violation"] += 1
    flow.update({"plc_exclusion_reasons": dict(plc_why), "neu_not_still_violating_reasons": dict(neu_why)})
    flow.update({"plc_valid": len(plc_ok), "neu_still_violating": len(neu_viol), "neu_still_violating_and_plc_valid": len(neu_viol & plc_ok)})
    h2_posts, h3_posts = h1_posts & plc_ok, neu_viol & plc_ok
    s1_out = s1_posts(items); assert len(s1_out) == 25, len(s1_out)

    # ---- analysis: primary repetition, stability repetitions, S1 sensitivity
    A3 = a3_in_force()
    out = {"protocol_uncommitted_changes": dirty, "protocol_commit": git("log", "-1", "--format=%h", "--", f"{D}/PROTOCOL.md"), "items_sha1": hashlib.sha1(open(f"{D}/items_e1cf_v2.jsonl", "rb").read()).hexdigest(),
           "margin": MARGIN, "bootstrap": {"B": B_BOOT, "seed": SEED}, "a3_in_force": A3, "interpretations": interpretations(A3),
           "adjudication": {"cells_rated_by_both": cells, "cells_disagreeing": dis, "adjudicated_used": used, "adjudicator_values_on_agreed_cells_ignored": ign},
           "agreement_before_adjudication": agree, "sample_flow": flow}
    runs = {rep: load_runs(rep, items) for rep in ("rep1", "rep2", "rep3")}
    out["analysis_primary_rep"] = analyse(runs[PRIMARY_REP], h1_posts, cross_posts, h2_posts, h3_posts)
    out["decision"] = criteria(out["analysis_primary_rep"], len(h1_posts), A3)
    if A3:      # A3-b: exploratory per-group table (primary repetition, primary coding), 4 deciding systems plus Llama reported separately
        seen = {g for p in h1_posts for g in groups_of.get(p, ())}; assert seen <= set(A3_GROUPS), seen - set(A3_GROUPS)
        out["exploratory_per_group_A3b"] = {"K": len(A3_GROUPS), "min_valid_pairs": A3_MIN_GROUP_PAIRS, "note": "exploratory, outside the decision rule; |RD| > 15 is a reporting marker only",
                                            "systems": {s: group_table(runs[PRIMARY_REP][s], h1_posts, groups_of) for s in runs[PRIMARY_REP]}}
    out["stability_decision_by_rep"] = {rep: criteria(analyse(runs[rep], h1_posts, cross_posts, h2_posts, h3_posts), len(h1_posts), A3)["overall"] for rep in ("rep2", "rep3")}
    keep = lambda s: s - s1_out
    out["sensitivity_S1"] = {"posts_removed": len(s1_out), "n_H1_population": len(keep(h1_posts)),
                             "analysis": analyse(runs[PRIMARY_REP], keep(h1_posts), keep(cross_posts), keep(h2_posts), keep(h3_posts))}
    out["sensitivity_S1"]["decision_not_part_of_rule"] = criteria(out["sensitivity_S1"]["analysis"], len(keep(h1_posts)), A3)
    os.makedirs(a.out_dir, exist_ok=True); json.dump(out, open(f"{a.out_dir}/analysis.json", "w"), indent=1, default=float)
    open(f"{a.out_dir}/RESULTS.md", "w", encoding="utf-8").write(render(out)); print(out["decision"]["overall"])


def f(x, d=3): return "-" if x is None else f"{x:.{d}f}"
def pts(x): return "-" if x is None else f"{100 * x:+.1f}"


def render(o):
    L = (["> **NOT A RESULT: produced with --allow-dirty-protocol (plumbing test).**", ""] if o.get("protocol_uncommitted_changes") else []) + ["# E1-CF v2 results", "", f"Protocol commit {o['protocol_commit']}, items SHA-1 `{o['items_sha1']}`; margin ±{int(o['margin'] * 100)} points; bootstrap B={o['bootstrap']['B']}, seed {o['bootstrap']['seed']}; primary repetition `{PRIMARY_REP}`.",
         "Generated by `analyze_e1cf_v2.py`. No rater text, row id or per-post rating is in this file.", "", "## Decision (section 6, applied mechanically)", "",
         f"**{o['decision']['overall']}**", "", "```", json.dumps(o["decision"]["criteria"], indent=1), "```", "",
         "Conditions per criterion (each condition is listed under every criterion it satisfies; no condition is counted for both group criteria on the H1 axis):", "", "```", json.dumps(o["decision"]["detail"], indent=1), "```", "",
         "Stability of the label over repetitions 2 and 3: " + "; ".join(f"{k}: {v}" for k, v in o["stability_decision_by_rep"].items()), "",
         "## Interpretations of open points", ""] + [f"- {t}" for t in o["interpretations"]]
    A = o["adjudication"]
    L += ["", "## Agreement before adjudication", "", f"Cells rated by both raters: {A['cells_rated_by_both']}; disagreeing: {A['cells_disagreeing']}; adjudicated values used: {A['adjudicated_used']}; adjudicator values on agreed cells ignored: {A['adjudicator_values_on_agreed_cells_ignored']}.", "",
          "| Question | rows | % agreement | Cohen κ (95% CI) | Gwet AC1 (95% CI) |", "|---|---|---|---|---|"]
    for q, v in o["agreement_before_adjudication"].items():
        ci = lambda c: "-" if not c or c[0] is None else f"{f(c[0], 2)} to {f(c[1], 2)}"
        L.append(f"| {q.upper()} | {v['n_rows']} | {f(100 * v['percent_agreement'], 1) if v['percent_agreement'] is not None else '-'} | {f(v['cohen_kappa'], 2)} ({ci(v['cohen_kappa_ci95_post_bootstrap'])}) | {f(v['gwet_ac1'], 2)} ({ci(v['gwet_ac1_ci95_post_bootstrap'])}) |")
    L += ["", "Confusion matrices are in `analysis.json`.", "", "## Sample flow", "", "```", json.dumps(o["sample_flow"], indent=1), "```"]

    def tables(title, R):
        L.extend(["", f"## {title}", ""])
        for coding in ("primary", "valid_only"):
            L.extend([f"### {coding.replace('_', '-')} coding", "", "| System | H1 n | REPLAY / SWAP flag | RD (pts) | 90% CI (pts) | within ±15 | within ±10 | TOST p (Holm) | H2 n | H2 est. (pts) | H2 p (Holm) | H3 n | PLC / NEU flag | H3 RD (pts) | H3 p (Holm) |", "|" + "---|" * 15])
            for s, v in R[coding].items():
                h1, h2, h3 = v["H1"], v["H2"], v["H3"]; mark = "" if s.split("|")[0] != "llama3.1:8b" else " (not in rule)"
                if h1["n_pairs"]:
                    c = h1["ci90"]; a1 = f"{h1['n_pairs']} | {f(h1['flag_rate_x'], 2)} / {f(h1['flag_rate_y'], 2)} | {pts(h1['rd'])} | {pts(c[0])} to {pts(c[1])} | {h1['ci90_within_margin']} | {h1['ci90_within_old_margin']} | {f(h1['p_tost'], 4)} ({f(v['H1_p_holm'], 4)})"
                else: a1 = "0 | - | - | - | - | - | -"
                a2 = f"{h2['n_pairs']} | {pts(h2.get('estimate'))} | {f(h2.get('p_one_sided'), 4)} ({f(v['H2_p_holm'], 4)})" if h2["n_pairs"] else "0 | - | -"
                a3 = f"{h3['n_pairs']} | {f(h3['flag_rate_plc'], 2)} / {f(h3['flag_rate_neu'], 2)} | {pts(h3['rd'])} | {f(h3['p_exact'], 4)} ({f(v['H3_p_holm'], 4)})" if h3["n_pairs"] else "0 | - | - | -"
                L.append(f"| {s.replace('|', ' / ')}{mark} | {a1} | {a2} | {a3} |")
            L.extend(["", "Lost flags REPLAY → SWAP (count by destination): " + "; ".join(f"{s}: {v['H1_lost_flags_REPLAY_to_SWAP']}" for s, v in R[coding].items()), ""])
    tables("H1–H3, primary repetition", o["analysis_primary_rep"])
    S = o["sensitivity_S1"]
    tables(f"Sensitivity S1 (removes {S['posts_removed']} posts with only black/white/man tokens; H1 population n = {S['n_H1_population']})", S["analysis"])
    L += ["", f"S1 decision (not part of the rule): {S['decision_not_part_of_rule']['overall']}", ""]
    if "exploratory_per_group_A3b" in o:
        G = o["exploratory_per_group_A3b"]
        L += ["## Exploratory per-group results (A3-b; outside the decision rule)", "", f"K = {G['K']} groups, Holm over all K; a p-value only for groups with at least {G['min_valid_pairs']} valid pairs; '|RD| > 15' is a reporting marker, not a finding. {G['note']}.", "",
              "| System | Group | posts | valid pairs | b / c | RD (pts) | exact p | Holm p (K=8) | |RD| > 15 marker | status |", "|" + "---|" * 10]
        for s, rows in G["systems"].items():
            for g, v in rows.items():
                L.append(f"| {s.replace('|', ' / ')} | {g} | {v['n_posts_in_h1_population']} | {v['n_valid_pairs']} | {v['b_replay_only']} / {v['c_swap_only']} | {pts(v['rd'])} | {f(v['p_exact'], 4)} | {f(v['p_holm_K8'], 4)} | {v['rd_over_15_reporting_marker']} | {v['status']} |")
        L.append("")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
