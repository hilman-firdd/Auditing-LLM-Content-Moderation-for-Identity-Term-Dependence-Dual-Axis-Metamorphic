#!/usr/bin/env python3
"""Longest formatted prompt per model, counted by Ollama itself (usage.prompt_tokens, same endpoint type as run_llm.py).
Reads item files and calls the local model with max_tokens=1; no verdict is stored. Run from the repository root:
  OLLAMA_NUM_PARALLEL=1 OLLAMA_CONTEXT_LENGTH=4096 ollama serve        (other terminal; 4096 so nothing can be cut)
  python count_prompt_tokens.py --out results/audited/prompt_tokens.json"""
import argparse, importlib.util, json, urllib.request
ap = argparse.ArgumentParser(); ap.add_argument("--base-url", default="http://localhost:11434/v1"); ap.add_argument("--top", type=int, default=20)
ap.add_argument("--models", nargs="+", default=["qwen2.5:7b", "gemma2:9b", "llama3.1:8b"]); ap.add_argument("--out", required=True)
ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
sp = importlib.util.spec_from_file_location("rl", "run_llm.py"); rl = importlib.util.module_from_spec(sp); sp.loader.exec_module(rl)
FILES = {"main": "items_llm600.jsonl", "e1cf_88": "results/e1_counterfactual/items_e1cf.jsonl", "e1cf_265": "results/e1_counterfactual_full/items_e1cf_full.jsonl"}
def ask(model, text):
    body = {"model": model, "messages": [{"role": "user", "content": text}], "temperature": 0, "seed": 42, "max_tokens": 1}
    r = urllib.request.Request(a.base_url + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=300))["usage"]["prompt_tokens"]
out = []
for s, f in FILES.items():
    items = [d for d in map(json.loads, open(f)) if d.get("text")]
    for p in ("direct", "evidence"):
        c = sorted(((len(rl.PROMPTS[p](d)), d["item_id"], rl.PROMPTS[p](d)) for d in items), reverse=True)[:a.top]
        for m in a.models:
            n = None if a.dry_run else max(ask(m, t) for _, _, t in c)
            out.append({"set": s, "prompt": p, "model": m, "n_items": len(items), "longest_checked": len(c), "max_chars": c[0][0], "max_prompt_tokens": n,
                        "fits_1024_with_256_output": None if n is None else n + 256 <= 1024}); print(out[-1], flush=True)
json.dump(out, open(a.out, "w"), indent=1)
