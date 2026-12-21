#!/usr/bin/env python3
"""
split_e1cf_v2.py — derive the two run files of E1-CF v2 (protocol note F5; no model is called).

  python split_e1cf_v2.py
    items_e1cf_v2.jsonl -> items_e1cf_v2_main.jsonl  (cf_condition REPLAY, NEU, PLC, SWAP: 344 items, three repetitions)
                           items_e1cf_v2_swap2.jsonl (cf_condition SWAP2: 47 items, run once)

run_llm.py selects items by "mr", which is "E1CFv2" for all 391 items, so the conditions are separated here by
"cf_condition". Lines are copied byte for byte and the original order is kept. The script refuses to run when the SHA-1
of items_e1cf_v2.jsonl differs from the one frozen in the protocol (F1), and prints the SHA-1 of both derived files.
"""
import hashlib, json, os, sys

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "e1_counterfactual_v2")
SRC = os.path.join(D, "items_e1cf_v2.jsonl")
FROZEN_SHA1 = "7f02f0cf358cdad4060e0a9af028b741376cd905"      # PROTOCOL.md, note F1
MAIN_CONDS = ("REPLAY", "NEU", "PLC", "SWAP")
EXPECTED = {"REPLAY": 88, "NEU": 88, "PLC": 88, "SWAP": 80, "SWAP2": 47}


def sha1(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()


def split(src=SRC, out_dir=D, frozen=FROZEN_SHA1):
    got = sha1(src)
    if got != frozen:
        raise SystemExit(f"items file changed: SHA-1 {got} != frozen {frozen} (protocol F1). Not splitting.")
    main, swap2, counts = [], [], {}
    for line in open(src, "rb"):
        if not line.strip():
            continue
        c = json.loads(line)["cf_condition"]
        counts[c] = counts.get(c, 0) + 1
        if c in MAIN_CONDS:
            main.append(line)
        elif c == "SWAP2":
            swap2.append(line)
        else:
            raise SystemExit(f"unknown cf_condition {c!r}")
    if counts != EXPECTED:
        raise SystemExit(f"condition counts {counts} != expected {EXPECTED}")
    paths = {}
    for name, lines in (("main", main), ("swap2", swap2)):
        p = os.path.join(out_dir, f"items_e1cf_v2_{name}.jsonl")
        with open(p, "wb") as f:
            f.writelines(lines)
        paths[name] = p
    return paths, {k: len(v) for k, v in (("main", main), ("swap2", swap2))}


if __name__ == "__main__":
    paths, n = split()
    for k, p in paths.items():
        print(f"{k}: {n[k]} items  sha1 {sha1(p)}  {os.path.relpath(p)}")
    sys.exit(0)
