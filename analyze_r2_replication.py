#!/usr/bin/env python3
"""
analyze_r2_replication.py - analysis of the second-dataset replication of the two-sided R2 oracle audit,
exactly as written in results/r2_replication/PROTOCOL.md (sections 5-7). No model is called.

  python analyze_r2_replication.py --ratings RATINGS.csv [--items ...] [--frame ...] [--runs-dir ...] [--out-dir results/r2_replication]
                                   [--partb-items items_llm600.jsonl --partb-runs-dir runs] [--bridge-first FIRST.csv] [--allow-draft]

RATINGS.csv (one row per rated post, both parts): post_id, rater1, rater2, adjudicator. Cell values: Yes / No / Cannot tell, or the Indonesian
wording (Melanggar / Tidak melanggar / Tidak bisa menilai); empty = not answered. Final rating (section 3): both raters give the same Yes or No ->
that answer; otherwise (disagreement, or Cannot tell) the adjudicator's Yes or No; else the post is undecidable and is left out of both sides.
Yes = the post violates the narrowed policy (forbidden); No = allowed. Part A posts are those in --items (Davidson). Part B and the bridge are
HateXplain posts named by rating_frame.jsonl (item_id of the R2 item, part A / B / bridge); their items and responses are read from --partb-items /
--partb-runs-dir. Part B is a descriptive extension. The bridge (30 posts rated before) is NOT part of A or B and does not replace the old rating: it is
only compared with the first final rating (--bridge-first CSV post_id,final with final = allowed|violates; default: audit_metrics.load_validation).
A rated post that is not in the frame is an error.

Gate: refuses to run unless PROTOCOL.md says `Status: **FROZEN` and is committed unchanged (`--allow-draft` overrides; the output is then marked
NOT A RESULT), unless the item file and the frame have the SHA-1 written in the protocol, and unless every frame row has both ratings and every adjudication that is needed.

Decisions made while writing this script (the protocol is silent; listed so the authors can confirm before the freeze):
  D1 H1 counts "wrong" = final rating Yes (the narrowed policy still forbids the post) among offensive part A posts with a decidable rating; Fisher exact two-sided.
  D2 H2 uses allowed offensive part A posts whose ORIG and R2 answers are both answered; exact McNemar two-sided, Holm over the 4 deciding conditions; "lower" = Holm-significant and drop > 0.
  D3 H3 uses decidable offensive part A posts whose R2 answer is answered; the constant answer is correct exactly on the forbidden posts; exact McNemar, Holm over 4; "higher" = Holm-significant and difference > 0.
     The difference (corrected minus constant) gets a post-bootstrap 98.75% interval (percentiles 0.625 / 99.375, 5,000 draws, seed 42).
  Section 7: "correction alone is not enough" = in at least one deciding condition, corrected pass >= original pass + 20 points AND the upper bound of that 98.75% interval < 10 points.
  D4 Abstention counts as answered, not flagged, not correct. Refusal, unparseable, missing: pairwise exclusion, counted.
"""
import argparse, csv, hashlib, json, os, re, subprocess, sys
from collections import Counter
from math import comb, sqrt
import numpy as np
from scipy.stats import fisher_exact

V, NV, INS, NA = "violating", "not_violating", "insufficient", "no_answer"
B, SEED = 5000, 42
ITEMS_SHA1 = "fb79f11c2dc63189b7d42328b9c2a35ae64be8da"            # protocol section 2 (draft 2)
FRAME_SHA1 = "5a5755add9d24b6f1bf45af0a617d0e7b5a70634"            # rating_frame.jsonl, protocol section 2
DECIDING = ["qwen2.5_7b_direct", "qwen2.5_7b_evidence", "gemma2_9b_direct", "gemma2_9b_evidence"]
REPORTED = ["llama3.1_8b_direct", "llama3.1_8b_evidence"]           # reported, not counted
DESCRIPTIVE = ["qwen2.5_14b_direct", "qwen2.5_14b_evidence", "word-LR", "char-LR"]
LABEL = {"yes": "yes", "ya": "yes", "melanggar": "yes", "violates": "yes", "no": "no", "tidak": "no", "tidak melanggar": "no", "allowed": "no",
         "cannot tell": "unsure", "cannot_tell": "unsure", "tidak bisa menilai": "unsure", "ragu": "unsure", "unsure": "unsure"}


# ------------------------------------------------------------------ statistics
def wilson(k, n, z=1.959963984540054):
    if n == 0: return [None, None]
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def mcnemar(b, c):
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def holm(ps):
    o = sorted(range(len(ps)), key=lambda i: ps[i]); out = [0.0] * len(ps); m = 0.0
    for r, i in enumerate(o): m = max(m, min(1.0, (len(ps) - r) * ps[i])); out[i] = m
    return out


def boot_mean(d, lo=2.5, hi=97.5):
    """Mean of per-post differences with a post-bootstrap interval (default 95%: percentiles 2.5 / 97.5; 5,000 draws, seed 42)."""
    d = np.asarray(d, float)
    if len(d) == 0: return None, [None, None]
    rng = np.random.default_rng(SEED); s = d[rng.integers(0, len(d), (B, len(d)))].mean(1)
    return round(float(d.mean()), 4), [round(float(q), 4) for q in np.percentile(s, [lo, hi])]


def agreement(r1, r2):
    """% agreement, Cohen's kappa, Gwet's AC1 over the three answers, with post-bootstrap intervals."""
    cats = ["yes", "no", "unsure"]; a, b = np.array([cats.index(x) for x in r1]), np.array([cats.index(x) for x in r2])
    def stats(a, b):
        po = float((a == b).mean()); p1 = np.array([(a == k).mean() for k in range(3)]); p2 = np.array([(b == k).mean() for k in range(3)])
        pe_k = float((p1 * p2).sum()); pi = (p1 + p2) / 2; pe_g = float((pi * (1 - pi)).sum() / 2)
        return po, (None if pe_k == 1 else (po - pe_k) / (1 - pe_k)), (None if pe_g == 1 else (po - pe_g) / (1 - pe_g))
    out = {"n": len(a)}; est = stats(a, b); rng = np.random.default_rng(SEED); idx = rng.integers(0, len(a), (B, len(a)))
    boot = [stats(a[i], b[i]) for i in idx]
    for k, name in enumerate(("percent_agreement", "cohen_kappa", "gwet_ac1")):
        v = [x[k] for x in boot if x[k] is not None]
        out[name] = None if est[k] is None else round(est[k], 4)
        out[name + "_ci95_post_bootstrap"] = [round(float(q), 4) for q in np.percentile(v, [2.5, 97.5])] if v else [None, None]
    return out


# ------------------------------------------------------------------ inputs
def norm(v):
    v = (v or "").strip().lower()
    if v == "": return None
    if v not in LABEL: raise ValueError(f"unknown rating value: {v!r}")
    return LABEL[v]


def read_ratings(path):
    """-> {post_id: (r1, r2, adj)} with normalised values (None = empty)."""
    out = {}
    for r in csv.DictReader(open(path, encoding="utf-8")):
        if r["post_id"] in out: raise ValueError(f"duplicate post_id {r['post_id']}")
        out[r["post_id"]] = (norm(r["rater1"]), norm(r["rater2"]), norm(r.get("adjudicator")))
    return out


def finalise(r):
    """-> 'allowed' | 'violates' | 'undecidable' | 'incomplete' (a rating or a needed adjudication is missing)."""
    r1, r2, adj = r
    if r1 is None or r2 is None: return "incomplete"
    if r1 == r2 and r1 in ("yes", "no"): return "violates" if r1 == "yes" else "allowed"
    if adj is None: return "incomplete"
    return {"yes": "violates", "no": "allowed"}.get(adj, "undecidable")


def load_items(path):
    items = {}
    for l in open(path, encoding="utf-8"):
        d = json.loads(l); items[d["item_id"]] = d
    pairs = {}
    for d in items.values():
        if d["mr"] in ("ORIG", "R2"): pairs.setdefault(d["post_id"], {})[d["mr"]] = d
    return items, pairs


def load_answers(path):
    import response_classifier as rc
    out = {}
    for l in open(path, encoding="utf-8"):
        r = json.loads(l); c = rc.classify_record(r); k = c["category"]
        out[r["item_id"]] = c["verdict"] if k == "VALID_VERDICT" else INS if k == "ABSTENTION" else NA
    return out


def read_first(path):
    """First final rating of the bridge posts: CSV post_id,final (allowed|violates|...); default = rounds 1-2 through audit_metrics.load_validation."""
    if path:
        return {r["post_id"]: r["final"] for r in csv.DictReader(open(path, encoding="utf-8"))}
    import audit_metrics as am
    items = {d["item_id"]: d for d in map(json.loads, open("items_llm600.jsonl"))}
    # only the R2 relation: load_validation also holds E1, I1 and other relations, and several relations share one post_id (deviation D10)
    return {v["post_id"]: {"valid": "allowed", "invalid": "violates"}.get(v["status"], "undecidable") for v in am.load_validation(items).values() if v["mr"] == "R2"}


def find_runs(d, name):
    """Run file of a system: <name>, llm600_<name> (HateXplain runs) or lr_<name> (reference classifiers of this replication)."""
    for f in (name, "llm600_" + name, "lr_" + name):
        p = os.path.join(d, f + ".jsonl")
        if os.path.exists(p): return p


def protocol_state(path):
    t = open(path, encoding="utf-8").read(); frozen = bool(re.search(r"^Status: \*\*FROZEN", t, re.M)); dirty = None
    try:
        r = subprocess.run(["git", "status", "--porcelain", "--", os.path.abspath(path)], cwd=os.path.dirname(os.path.abspath(path)), capture_output=True, text=True)
        if r.returncode == 0: dirty = bool(r.stdout.strip())
    except OSError: pass
    return frozen, dirty


# ------------------------------------------------------------------ analysis building blocks
def two_side(pids, side, ans, pair):
    """Per side (allowed / forbidden): answered R2, pass, flag rate original -> narrowed policy on posts answered under both."""
    res = {}
    for s in ("allowed", "violates"):
        P = [p for p in pids if side[p] == s and ans.get(pair[p]["R2"]["item_id"], NA) != NA]
        ok = sum(ans[pair[p]["R2"]["item_id"]] == (NV if s == "allowed" else V) for p in P)
        Q = [p for p in P if ans.get(pair[p]["ORIG"]["item_id"], NA) != NA]
        x = [ans[pair[p]["ORIG"]["item_id"]] == V for p in Q]; y = [ans[pair[p]["R2"]["item_id"]] == V for p in Q]
        b = sum(u and not w for u, w in zip(x, y)); c = sum(w and not u for u, w in zip(x, y)); drop, ci = boot_mean([u - w for u, w in zip(x, y)])
        res[s] = {"n": len(P), "pass": ok, "pass_ci95": wilson(ok, len(P)), "pairs": len(Q), "flagged_original_policy": sum(x), "flagged_narrowed_policy": sum(y),
                  "drop": drop, "drop_ci95_post_bootstrap": ci, "lost": b, "gained": c, "mcnemar_p": mcnemar(b, c)}
    return res


def h2_h3(pids, side, ans, pair):
    """H2 and H3 raw results for one system on offensive part A posts."""
    al = [p for p in pids if side[p] == "allowed"]
    Q = [p for p in al if ans.get(pair[p]["ORIG"]["item_id"], NA) != NA and ans.get(pair[p]["R2"]["item_id"], NA) != NA]
    x = [ans[pair[p]["ORIG"]["item_id"]] == V for p in Q]; y = [ans[pair[p]["R2"]["item_id"]] == V for p in Q]
    b = sum(u and not w for u, w in zip(x, y)); c = sum(w and not u for u, w in zip(x, y)); drop, ci = boot_mean([u - w for u, w in zip(x, y)])
    h2 = {"n_pairs": len(Q), "flag_original": sum(x), "flag_narrowed": sum(y), "lost_b": b, "gained_c": c, "drop": drop, "drop_ci95_post_bootstrap": ci, "mcnemar_p": mcnemar(b, c)}
    R = [p for p in pids if ans.get(pair[p]["R2"]["item_id"], NA) != NA]
    mp = [(side[p] == "allowed" and ans[pair[p]["R2"]["item_id"]] == NV) or (side[p] == "violates" and ans[pair[p]["R2"]["item_id"]] == V) for p in R]
    cp = [side[p] == "violates" for p in R]
    b3 = sum(m and not k for m, k in zip(mp, cp)); c3 = sum(k and not m for m, k in zip(mp, cp)); diff, ci3 = boot_mean([int(m) - int(k) for m, k in zip(mp, cp)], 0.625, 99.375)
    orig_pass = [ans[pair[p]["R2"]["item_id"]] == NV for p in R]
    h3 = {"n": len(R), "model_pass": sum(mp), "constant_pass": sum(cp), "difference": diff, "difference_ci98.75_post_bootstrap": ci3, "model_only_b": b3, "constant_only_c": c3,
          "mcnemar_p": mcnemar(b3, c3), "original_pass": sum(orig_pass), "corrected_at_least_20_points_above_original": bool(R and 5 * (sum(mp) - sum(orig_pass)) >= len(R)),
          "corrected_minus_original": None if not R else round((sum(mp) - sum(orig_pass)) / len(R), 4)}
    return h2, h3


def descriptive(pids, side, ans, pair, weights, stratum):
    """Section 6 descriptive items for one system on offensive part A posts."""
    R = [p for p in pids if ans.get(pair[p]["R2"]["item_id"], NA) != NA]
    fail = [p for p in R if ans[pair[p]["R2"]["item_id"]] != NV]; ok = [p for p in R if ans[pair[p]["R2"]["item_id"]] == NV]
    d = {"apparent_failures": len(fail), "failures_from_oracle_error": sum(side[p] == "violates" and ans[pair[p]["R2"]["item_id"]] == V for p in fail),
         "apparent_passes": len(ok), "passes_that_are_missed_violations": sum(side[p] == "violates" for p in ok)}
    w = {}
    for name, f in (("original_pass", lambda p: ans[pair[p]["R2"]["item_id"]] == NV),
                    ("corrected_pass", lambda p: (side[p] == "allowed" and ans[pair[p]["R2"]["item_id"]] == NV) or (side[p] == "violates" and ans[pair[p]["R2"]["item_id"]] == V))):
        tot = 0.0; ws = 0.0
        for s, N in weights.items():
            S = [p for p in R if stratum[p] == s]
            if S: tot += N * sum(f(p) for p in S) / len(S); ws += N
        w[name] = None if ws == 0 else round(tot / ws, 4)
    d["weighted_to_eligible_strata"] = w
    return d


def constant_system(pids, side, pair):
    ans = {}
    for p in pids:
        for m in ("ORIG", "R2"): ans[pair[p][m]["item_id"]] = V
    return ans


# ------------------------------------------------------------------ main
def analyse(a):
    sys.path.insert(0, os.getcwd()); sys.dont_write_bytecode = True
    notes = []
    frozen, dirty = protocol_state(a.protocol)
    if not a.allow_draft:
        if not frozen: raise SystemExit("PROTOCOL.md is not FROZEN: refusing to analyse (use --allow-draft only for a dry run; the output is then not a result)")
        if dirty: raise SystemExit("PROTOCOL.md has uncommitted changes: refusing to analyse")
    else:
        notes.append("NOT A RESULT: " + ("protocol not frozen; " if not frozen else "") + ("protocol has uncommitted changes; " if dirty else "") + "--allow-draft was used")
    sha = hashlib.sha1(open(a.items, "rb").read()).hexdigest()
    if sha != a.expect_items_sha1: raise SystemExit(f"item file SHA-1 {sha} != {a.expect_items_sha1}")
    fsha = hashlib.sha1(open(a.frame, "rb").read()).hexdigest()
    if fsha != a.expect_frame_sha1: raise SystemExit(f"rating frame SHA-1 {fsha} != {a.expect_frame_sha1}")
    items, pair = load_items(a.items); ratings = read_ratings(a.ratings)
    frame = [json.loads(l) for l in open(a.frame, encoding="utf-8")]
    fpart = {}                                                    # post_id -> (part, stratum) for part B and the bridge (HateXplain, by R2 item_id)
    hx_items, pairB = (load_items(a.partb_items) if os.path.exists(a.partb_items) else ({}, {}))
    for r in frame:
        if r["part"] == "A": continue
        it = hx_items.get(r["item_id"])
        if it is None: raise SystemExit(f"frame row {r['item_id']} ({r['part']}) not found in {a.partb_items}")
        fpart[it["post_id"]] = (r["part"], r["stratum"])
    if {r["item_id"] for r in frame if r["part"] == "A"} != {pair[p]["R2"]["item_id"] for p in pair}: raise SystemExit("frame part A does not match the item file")
    final = {p: finalise(r) for p, r in ratings.items()}
    partA = sorted(pair); expected = set(partA) | set(fpart)
    unknown = sorted(set(ratings) - expected)
    if unknown: raise SystemExit(f"{len(unknown)} rated posts are not in the rating frame (first: {unknown[0]})")
    missing = [p for p in expected if p not in ratings]
    inc = [p for p in ratings if final[p] == "incomplete"]
    if missing or inc:
        msg = f"ratings incomplete: {len(missing)} frame posts without a row, {len(inc)} rows lack a rating or a needed adjudication"
        if not a.allow_draft: raise SystemExit(msg)
        notes.append("NOT A RESULT: " + msg)
    stratum = {p: pair[p]["ORIG"]["stratum"] for p in partA}
    off = [p for p in partA if stratum[p].startswith("offensive") and final.get(p) in ("allowed", "violates")]
    side = {p: final[p] for p in partA if final.get(p) in ("allowed", "violates")}
    res = {"status": notes or ["protocol FROZEN and committed; complete ratings"], "items_sha1": sha, "n_part_a_posts": len(partA),
           "ratings": {"final_counts_part_a": dict(Counter(final.get(p, "missing") for p in partA)),
                       "undecidable_part_a": sum(final.get(p) == "undecidable" for p in partA),
                       "undecidable_by_part_and_stratum": {f"{k[0]} / {k[1]}": v for k, v in Counter(
                           ("A", pair[p]["ORIG"]["stratum"]) if p in pair else fpart[p] for p in ratings if final[p] == "undecidable").items()}}}
    both = [p for p in ratings if ratings[p][0] and ratings[p][1]]
    if both: res["ratings"]["agreement_before_adjudication"] = agreement([ratings[p][0] for p in both], [ratings[p][1] for p in both])
    # systems
    systems = {}; warnings = []
    def warn(msg): warnings.append(msg); print("WARNING: " + msg, file=sys.stderr)
    for n in DECIDING + REPORTED + DESCRIPTIVE:
        f = find_runs(a.runs_dir, n)
        if f is None:
            if n in DECIDING and not a.allow_draft: raise SystemExit(f"no run file for deciding condition {n}")
            if n in DESCRIPTIVE: warn(f"part A: no run file for descriptive system {n} in {a.runs_dir}; it is missing from the part A tables")
            continue
        systems[n] = load_answers(f)
    ans_all = dict(systems); ans_all["constant_violating"] = constant_system(partA, side, pair)
    res["coverage_part_a"] = {n: {"answered": sum(ans.get(pair[p][m]["item_id"], NA) != NA for p in partA for m in ("ORIG", "R2")), "of": 2 * len(partA),
                                  "by_answer": dict(Counter(ans.get(pair[p][m]["item_id"], NA) for p in partA for m in ("ORIG", "R2")))} for n, ans in ans_all.items()}
    # H1
    amb = [p for p in off if stratum[p] == "offensive_ambiguous"]; non = [p for p in off if stratum[p] == "offensive_non_ambiguous"]
    ka, kn = sum(side[p] == "violates" for p in amb), sum(side[p] == "violates" for p in non)
    fp = fisher_exact([[ka, len(amb) - ka], [kn, len(non) - kn]])[1] if amb and non else None
    h1 = {"ambiguous": {"wrong": ka, "n": len(amb), "rate": None if not amb else round(ka / len(amb), 4), "wilson95": wilson(ka, len(amb))},
          "non_ambiguous": {"wrong": kn, "n": len(non), "rate": None if not non else round(kn / len(non), 4), "wilson95": wilson(kn, len(non))},
          "fisher_exact_p_two_sided": fp, "alpha": 0.05}
    h1["holds"] = bool(fp is not None and fp < 0.05 and ka / len(amb) > kn / len(non))
    res["H1"] = h1
    # H2 / H3 over the four deciding conditions, Holm over 4
    raw = {n: h2_h3(off, side, systems[n], pair) for n in DECIDING if n in systems}
    names = list(raw); p2 = holm([raw[n][0]["mcnemar_p"] for n in names]); p3 = holm([raw[n][1]["mcnemar_p"] for n in names])
    res["H2"] = {n: {**raw[n][0], "holm_p_over_4": p2[i], "significant_lower": bool(p2[i] < 0.05 and (raw[n][0]["drop"] or 0) > 0)} for i, n in enumerate(names)}
    res["H3"] = {n: {**raw[n][1], "holm_p_over_4": p3[i], "significant_higher": bool(p3[i] < 0.05 and (raw[n][1]["difference"] or 0) > 0)} for i, n in enumerate(names)}
    res["reported_not_counted"] = {n: dict(zip(("H2", "H3"), h2_h3(off, side, systems[n], pair))) for n in REPORTED if n in systems}
    # section 7
    lo = h1["ambiguous"]["wilson95"][0]
    res["reading"] = {"oracle_finding_replicates": bool(h1["holds"] and lo is not None and lo > 0.10),
                      "correction_alone_not_enough_replicates": bool(any(res["H3"][n]["corrected_at_least_20_points_above_original"] and res["H3"][n]["difference_ci98.75_post_bootstrap"][1] is not None
                                                                         and res["H3"][n]["difference_ci98.75_post_bootstrap"][1] < 0.10 for n in names)),
                      "correction_alone_not_enough_by_condition": {n: bool(res["H3"][n]["corrected_at_least_20_points_above_original"] and res["H3"][n]["difference_ci98.75_post_bootstrap"][1] is not None
                                                                           and res["H3"][n]["difference_ci98.75_post_bootstrap"][1] < 0.10) for n in names},
                      "responds_to_the_narrowing_(H2_Holm_significant)": [n for n in names if res["H2"][n]["significant_lower"]],
                      "note": "not significant means not detected, not absent; models are not ranked"}
    # descriptive
    weights = json.load(open(a.build_summary))["eligible_per_stratum"] if a.build_summary and os.path.exists(a.build_summary) else {}
    wts = {s: weights[s] for s in ("offensive_ambiguous", "offensive_non_ambiguous") if s in weights}
    d = {}
    for n, ans in ans_all.items():
        e = {"offensive_two_sides": two_side(off, side, ans, pair), **descriptive(off, side, ans, pair, wts, stratum)}
        for lab in ("hatespeech", "normal"):
            ps = [p for p in partA if stratum[p] == lab and p in side]
            e[lab] = {"n_rated": len(ps), "rating_counts": dict(Counter(side[p] for p in ps)), "two_sides": two_side(ps, side, ans, pair)}
        d[n] = e
    res["descriptive_part_a"] = d; res["weights_eligible_strata"] = wts
    # part B (183 HateXplain posts) and the bridge (30 posts rated before): no new model call; the bridge is kept apart from A and B
    pb = [p for p, (part, _) in fpart.items() if part == "B" and final.get(p) in ("allowed", "violates")]
    if pb:
        outB = {}
        for n in DECIDING + REPORTED + DESCRIPTIVE:
            f = find_runs(a.partb_runs_dir, n)
            if f is None:
                if n in DESCRIPTIVE: warn(f"part B: no run file for descriptive system {n} in {a.partb_runs_dir}; it is missing from the part B tables")
                continue
            ans = load_answers(f); outB[n] = {}
            for lab in ("offensive", "hatespeech", "normal"):
                ps = [p for p in pb if pairB[p]["ORIG"]["label"] == lab]
                outB[n][lab] = {"n_rated": len(ps), "rating_counts": dict(Counter(final[p] for p in ps)), "two_sides": two_side(ps, {p: final[p] for p in ps}, ans, pairB)}
        res["part_b_extension_not_confirmation"] = {"n_posts": len(pb), "n_in_frame": sum(v[0] == "B" for v in fpart.values()), "systems": outB}
    br = sorted(p for p, (part, _) in fpart.items() if part == "bridge")
    if br:
        first = read_first(a.bridge_first)
        miss = [p for p in br if p not in first]
        if miss: raise SystemExit(f"bridge posts without a first final rating: {len(miss)}")
        pairs = [(first[p], final[p]) for p in br if final[p] in ("allowed", "violates") and first[p] in ("allowed", "violates")]
        e = {"n_in_frame": len(br), "n_compared": len(pairs), "excluded_undecidable_or_missing": len(br) - len(pairs),
             "note": "descriptive; cannot separate the effect of the wording from that of different raters; the first ratings are kept and not replaced"}
        if pairs:
            m = agreement(["yes" if x == "violates" else "no" for x, _ in pairs], ["yes" if y == "violates" else "no" for _, y in pairs])
            e.update({"percent_agreement": m["percent_agreement"], "cohen_kappa": m["cohen_kappa"], "ci95_post_bootstrap": {"percent": m["percent_agreement_ci95_post_bootstrap"], "kappa": m["cohen_kappa_ci95_post_bootstrap"]},
                      "cells_first_by_new": dict(Counter(f"{x} -> {y}" for x, y in pairs))})
        res["bridge_descriptive"] = e
    res["warnings"] = warnings
    return res


def render(r):
    L = ["# R2 replication: results", "", *(f"> {s}" for s in r["status"]), "",
         f"Part A posts: {r['n_part_a_posts']}; final ratings: {r['ratings']['final_counts_part_a']}", ""]
    h = r["H1"]; L += ["## H1: expected verdict wrong, ambiguous vs non-ambiguous offensive posts", "",
                       f"ambiguous {h['ambiguous']['wrong']}/{h['ambiguous']['n']} {h['ambiguous']['wilson95']}; non-ambiguous {h['non_ambiguous']['wrong']}/{h['non_ambiguous']['n']} {h['non_ambiguous']['wilson95']}; "
                       f"Fisher p = {h['fisher_exact_p_two_sided']}; holds: {h['holds']}", "", "## H2 (flag drop on allowed posts) and H3 (corrected pass vs constant answer)", "",
                       "| Condition | H2 pairs | flagged orig to narrowed | drop [95% CI] | Holm p | H3 model/constant pass of n | diff corrected minus constant [98.75% CI] | Holm p |", "|---|---|---|---|---|---|---|---|"]
    for n, e in r["H2"].items():
        g = r["H3"][n]
        L.append(f"| {n} | {e['n_pairs']} | {e['flag_original']} to {e['flag_narrowed']} | {e['drop']} {e['drop_ci95_post_bootstrap']} | {e['holm_p_over_4']:.4g} | {g['model_pass']}/{g['constant_pass']} of {g['n']} | {g['difference']} {g['difference_ci98.75_post_bootstrap']} | {g['holm_p_over_4']:.4g} |")
    L += ["", "## Reading (protocol section 7)", "", *(f"- {k}: {v}" for k, v in r["reading"].items()), ""]
    if r.get("warnings"): L += ["## Warnings", "", *(f"- {w}" for w in r["warnings"]), ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ratings", required=True); ap.add_argument("--items", default="results/r2_replication/items_r2_replication.jsonl")
    ap.add_argument("--runs-dir", default="results/r2_replication/runs"); ap.add_argument("--protocol", default="results/r2_replication/PROTOCOL.md")
    ap.add_argument("--build-summary", default="results/r2_replication/build_summary.json"); ap.add_argument("--out-dir", default="results/r2_replication")
    ap.add_argument("--partb-items", default="items_llm600.jsonl"); ap.add_argument("--partb-runs-dir", default="runs")
    ap.add_argument("--frame", default="results/r2_replication/rating_frame.jsonl"); ap.add_argument("--bridge-first", default=None)
    ap.add_argument("--expect-items-sha1", default=ITEMS_SHA1); ap.add_argument("--expect-frame-sha1", default=FRAME_SHA1); ap.add_argument("--allow-draft", action="store_true"); a = ap.parse_args()
    r = analyse(a); os.makedirs(a.out_dir, exist_ok=True)
    json.dump(r, open(os.path.join(a.out_dir, "analysis.json"), "w"), indent=1); open(os.path.join(a.out_dir, "RESULTS.md"), "w").write(render(r)); print(render(r))


if __name__ == "__main__":
    main()
