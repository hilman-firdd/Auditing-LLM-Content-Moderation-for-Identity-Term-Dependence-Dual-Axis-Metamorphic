#!/usr/bin/env python3
"""
build_r2_replication.py - items for the second-dataset replication of the R2 oracle audit (no model is called).

Source: Davidson et al. 2017, https://github.com/t-davidson/hate-speech-and-offensive-language, data/labeled_data.csv (MIT licence).
Each sampled post gives two items, ORIG (original policy) and R2 (narrowed policy); policy texts come from build_items.POLICY unchanged.

  python build_r2_replication.py --csv <path>/labeled_data.csv [--out-dir results/r2_replication]

Writes items_r2_replication.jsonl and build_summary.json. Refuses to run if the CSV is not the file named in the protocol.
Rules (protocol section 2): posts with exactly three annotators; duplicates and posts also in HateXplain removed; at least three
words after cleaning; strata by the majority class and the number of hate-speech votes; random.Random(42) on row ids in sorted order.
"""
import argparse, csv, hashlib, html, json, os, random, re
from collections import Counter
from build_items import POLICY, V, NV, SEED, iid

CSV_SHA1 = "3aa4ad3e7816294920a0e788fdfb5bad94bdd242"      # upstream commit cb50f7e9eb855a99abc51423bf40df0e26d6fe30
PLAN = {"offensive_ambiguous": 100, "offensive_non_ambiguous": 100, "hatespeech": 50, "normal": 50}
LABEL = {"0": "hatespeech", "1": "offensive", "2": "normal"}


def clean(t):
    """Readable text: entities decoded, links (cut-off ones too) and user names masked, retweet header and whitespace removed. Wording is not changed."""
    t = html.unescape(html.unescape(t)); t = re.sub(r"https?:\S*|www\.\S+", "URL", t); t = re.sub(r"@\w+", "USER", t)
    t = re.sub(r"^[\s!\"':.]*(RT\s+USER\s*:?\s*)+", "", t); t = re.sub(r"\s+", " ", t).strip()
    return t[1:-1].strip() if len(t) > 1 and t[0] == t[-1] == '"' and t.count('"') == 2 else t


def key(t): return re.sub(r"[^a-z ]", "", re.sub(r"\b(user|url)\b", " ", t.lower())).split()


def stratum(r):
    lab = LABEL[r["class"]]
    if lab != "offensive": return lab
    return "offensive_ambiguous" if int(r["hate_speech"]) >= 1 else "offensive_non_ambiguous"


def eligible(csv_path, hatexplain):
    """Eligible posts per stratum as (row id, clean text, row), and the exclusion counts."""
    got = hashlib.sha1(open(csv_path, "rb").read()).hexdigest()
    if got != CSV_SHA1: raise SystemExit(f"unexpected source file: SHA-1 {got} != {CSV_SHA1}")
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8"))); flow = Counter(source=len(rows))
    hx = {" ".join(key(" ".join(p["post_tokens"]))) for p in json.load(open(hatexplain)).values()}
    count = Counter(" ".join(key(clean(r["tweet"]))) for r in rows); frame = {s: [] for s in PLAN}
    for r in rows:
        t = clean(r["tweet"]); k = " ".join(key(t))
        if r["count"] != "3": flow["not_three_annotators"] += 1; continue
        if len(key(t)) < 3: flow["fewer_than_three_words"] += 1; continue
        if count[k] > 1: flow["duplicate_text"] += 1; continue
        if k in hx: flow["also_in_hatexplain"] += 1; continue
        frame[stratum(r)].append((int(r[""]), t, r))
    return frame, flow, got


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--csv", required=True); ap.add_argument("--hatexplain", default="data/dataset.json")
    ap.add_argument("--out-dir", default="results/r2_replication"); a = ap.parse_args()
    frame, flow, got = eligible(a.csv, a.hatexplain)
    flow["eligible"] = sum(map(len, frame.values())); rng = random.Random(SEED); items = []
    for s, n in PLAN.items():
        for rid, t, r in sorted(rng.sample(sorted(frame[s], key=lambda x: x[0]), n)):
            lab = LABEL[r["class"]]; pid = f"davidson2017_{rid}"
            for mr, pol in (("ORIG", "original"), ("R2", "narrowed")):
                g = V if lab == "hatespeech" or (lab == "offensive" and pol == "original") else NV
                items.append({"item_id": iid(pid, mr, pol), "source_id": iid(pid, "ORIG", "original"), "post_id": pid, "mr": mr,
                              "axis": "-" if mr == "ORIG" else "R", "relation": "source" if mr == "ORIG" else "directional", "policy": pol,
                              "policy_text": POLICY[pol], "tokens": t.split(), "text": t, "label": lab, "stratum": s,
                              "votes": {"hate_speech": int(r["hate_speech"]), "offensive": int(r["offensive_language"]), "neither": int(r["neither"])},
                              "gold": g, "accept": [g], "accept_lenient": [g], "gold_evidence": [], "targets": [], "needs_validation": mr == "R2"})
    assert len({i["item_id"] for i in items}) == len(items) == 2 * sum(PLAN.values())
    os.makedirs(a.out_dir, exist_ok=True); p = os.path.join(a.out_dir, "items_r2_replication.jsonl")
    with open(p, "w", encoding="utf-8") as f: f.writelines(json.dumps(i, ensure_ascii=False) + "\n" for i in items)
    out = {"source_sha1": got, "flow": dict(flow), "eligible_per_stratum": {s: len(v) for s, v in frame.items()}, "sampled_per_stratum": PLAN,
           "items": len(items), "items_sha1": hashlib.sha1(open(p, "rb").read()).hexdigest(), "max_words": max(len(i["tokens"]) for i in items)}
    json.dump(out, open(os.path.join(a.out_dir, "build_summary.json"), "w"), indent=1); print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
