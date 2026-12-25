#!/bin/bash
# run_queue.sh — ONE sequential queue for the remaining prompt-ablation runs and the E1-CF repetitions (reviewer R3).
#
# Why: running run_repeats.sh and run_ablation.sh at the same time on one GPU made Ollama swap models back and forth;
# requests timed out (ReadTimeout) and throughput fell to ~0.5 items/s. Here a single process works through the
# conditions model by model, so each model is loaded once. Same items, prompts and uniform setting as the other scripts
# (6 parallel slots, 1,024 context, max 256 output tokens, temperature 0, seed 42). Resumable: finished items are kept,
# GENERATION_ERROR records are asked again. Nothing in runs/ or results/ is touched.
#
#   export OLLAMA_NUM_PARALLEL=6 OLLAMA_CONTEXT_LENGTH=1024     (Ollama must be started with the same setting)
#   nohup caffeinate -is ./run_queue.sh > logs/queue.log 2>&1 &
#
# Battery guard: before each condition, if the laptop runs on battery at <= MIN_BATT % (default 8) the queue stops cleanly
# (exit 3). Plug in and run the same command again.
# Timing: logs/queue_times.tsv gets one line per finished condition (start, end, seconds, items done, items/s).
set -e
cd "$(dirname "$0")"
# An unknown mode must not fall through to the old ablation queue below (it would run the wrong work and end with exit 0). No argument = that old queue.
case "${1:-}" in
  ""|main|e1cf_v2|e1cf_full|r2_replication) ;;
  *) echo "run_queue.sh: unknown mode '$1' (known: main e1cf_v2 e1cf_full r2_replication; no argument = the old ablation queue). Nothing was run." >&2; exit 2 ;;
esac
. ./run_common.sh
MIN_BATT=${MIN_BATT:-8}
check_python; check_ollama; check_models qwen2.5:7b llama3.1:8b gemma2:9b
mkdir -p runs_ablation runs_repeat logs
TIMES=logs/queue_times.tsv; [ -f "$TIMES" ] || printf "start\tend\tseconds\tmodel\tprompt\tfile\titems_in_file\tnew_items\titems_per_s\n" > "$TIMES"

battery_guard() {
  local line pct
  line=$(pmset -g batt 2>/dev/null | grep -i InternalBattery || true)
  pct=$(echo "$line" | grep -o '[0-9]*%' | head -1 | tr -d '%')
  if echo "$line" | grep -q discharging && [ -n "$pct" ] && [ "$pct" -le "$MIN_BATT" ]; then
    log "STOP: on battery at ${pct}% (<= ${MIN_BATT}%). Plug in, then run ./run_queue.sh again (resumes)."; exit 3
  fi
}

# cond ITEMS MODEL PROMPT OUT [extra args]
cond() {
  local items=$1 m=$2 p=$3 out=$4; shift 4
  battery_guard
  local t0 t1 n0 n1 s
  t0=$(date +%s); n0=$( [ -f "$out" ] && wc -l < "$out" | tr -d ' ' || echo 0 )
  run_one "$items" "$m" "$p" "$out" "$@"
  t1=$(date +%s); n1=$(wc -l < "$out" | tr -d ' '); s=$((t1 - t0)); [ "$s" -gt 0 ] || s=1
  printf "%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n" "$(date -r $t0 '+%m-%d %H:%M:%S')" "$(date -r $t1 '+%m-%d %H:%M:%S')" "$s" "$m" "$p" "$out" "$n1" "$((n1 - n0))" \
    "$(echo "scale=3; ($n1 - $n0) / $s" | bc)" >> "$TIMES"
}

# ---- ./run_queue.sh e1cf_v2 : E1-CF v2 (protocol results/e1_counterfactual_v2/PROTOCOL.md, frozen; notes F2, F5, F6).
# 344 main items x 3 repetitions + 47 SWAP2 items once, per system (6 systems) = 6,192 + 282 = 6,474 calls. One model at a time,
# so each model is loaded once. Resumable; same battery guard and timing log. Outputs only under results/e1_counterfactual_v2/runs/
# (runs/, runs_repeat/ and v1 files are not touched, so this branch runs before the manifest lines below).
# No analysis of the outputs is allowed until human validation is complete (protocol F4); only completeness checks.
if [ "${1:-}" = e1cf_v2 ]; then
  V2=results/e1_counterfactual_v2; REPS_=(${REPS:-1 2 3}); MODELS_=(${MODELS:-qwen2.5:7b llama3.1:8b gemma2:9b}); PROMPTS_=(${PROMPTS:-direct evidence})
  "$P" split_e1cf_v2.py || die "items file does not match the frozen protocol (F1)"
  mkdir -p "$V2/runs"
  "$P" env_manifest.py --out "$V2/runs/manifest_queue_$(date +%Y%m%d_%H%M%S).json" \
       --note "E1-CF v2; protocol commit $(git log -1 --format=%h -- $V2/PROTOCOL.md); items sha1 $(shasum $V2/items_e1cf_v2.jsonl | cut -d' ' -f1)"
  log "E1CF_V2 START reps=${REPS_[*]} models=${MODELS_[*]} prompts=${PROMPTS_[*]}"
  for m in "${MODELS_[@]}"; do
    for r in "${REPS_[@]}"; do for p in "${PROMPTS_[@]}"; do
      cond $V2/items_e1cf_v2_main.jsonl "$m" "$p" "$V2/runs/rep$r/${m//:/_}_$p.jsonl"
    done; done
    for p in "${PROMPTS_[@]}"; do cond $V2/items_e1cf_v2_swap2.jsonl "$m" "$p" "$V2/runs/swap2/${m//:/_}_$p.jsonl"; done
  done
  log "QUEUE DONE (e1cf_v2)"; exit 0
fi

# ---- ./run_queue.sh e1cf_full : E1-CF on the full test split (protocol results/e1_counterfactual_full/PROTOCOL.md, frozen; section 3).
# 1,325 items x 6 LLM systems = 7,950 calls, one model at a time (each model loaded once), resumable, same battery guard and timing log.
# Also writes the LR baselines (S5, no LLM). Outputs only under results/e1_counterfactual_full/runs/.
if [ "${1:-}" = e1cf_full ]; then
  FD=results/e1_counterfactual_full; MODELS_=(${MODELS:-qwen2.5:7b llama3.1:8b gemma2:9b}); PROMPTS_=(${PROMPTS:-direct evidence})
  mkdir -p "$FD/runs"
  "$P" build_e1cf_full.py > /dev/null || die "items do not match the frozen protocol"
  "$P" env_manifest.py --out "$FD/runs/manifest_queue_$(date +%Y%m%d_%H%M%S).json" \
       --note "E1-CF full; protocol commit $(git log -1 --format=%h -- $FD/PROTOCOL.md); items sha1 $(shasum $FD/items_e1cf_full.jsonl | cut -d' ' -f1)"
  [ -f "$FD/runs/cf_char-LR.jsonl" ] || "$P" baseline.py --data data/dataset.json --splits data/post_id_divisions.json --items $FD/items_e1cf_full.jsonl --out-prefix $FD/runs/cf
  log "E1CF_FULL START models=${MODELS_[*]} prompts=${PROMPTS_[*]}"
  for m in "${MODELS_[@]}"; do for p in "${PROMPTS_[@]}"; do
    cond $FD/items_e1cf_full.jsonl "$m" "$p" "$FD/runs/${m//:/_}_$p.jsonl"
  done; done
  log "QUEUE DONE (e1cf_full)"; exit 0
fi

# ---- ./run_queue.sh r2_replication : R2 replication on Davidson et al. 2017 (protocol results/r2_replication/PROTOCOL.md, FROZEN; section 4).
# 600 items x 6 LLM systems = 3,600 calls, one model at a time (each model loaded once), resumable, same battery guard and timing log.
# Also writes the LR baselines (no LLM). Outputs only under results/r2_replication/runs/. Refuses to start unless the protocol says FROZEN,
# protocol and items are committed unchanged, and the items SHA-1 is the one in the protocol. Only completeness checks are allowed on the
# outputs before the ratings are complete (check_r2_replication_runs.py). No qwen2.5:14b here (not pulled; would need its own note).
if [ "${1:-}" = r2_replication ]; then
  RD=results/r2_replication; R2_SHA1=fb79f11c2dc63189b7d42328b9c2a35ae64be8da
  MODELS_=(${MODELS:-qwen2.5:7b llama3.1:8b gemma2:9b}); PROMPTS_=(${PROMPTS:-direct evidence})
  [ "$(shasum $RD/items_r2_replication.jsonl | cut -d' ' -f1)" = "$R2_SHA1" ] || die "items do not match the frozen SHA-1 $R2_SHA1"
  grep -q '^Status: \*\*FROZEN' $RD/PROTOCOL.md || die "protocol is not FROZEN"
  git diff --quiet HEAD -- $RD/PROTOCOL.md $RD/items_r2_replication.jsonl && git ls-files --error-unmatch $RD/PROTOCOL.md $RD/items_r2_replication.jsonl >/dev/null \
    || die "protocol or items are not committed unchanged"
  mkdir -p "$RD/runs"
  "$P" env_manifest.py --out "$RD/runs/manifest_queue_$(date +%Y%m%d_%H%M%S).json" \
       --note "R2 replication; protocol commit $(git log -1 --format=%h -- $RD/PROTOCOL.md); items sha1 $R2_SHA1"
  [ -f "$RD/runs/lr_char-LR.jsonl" ] || "$P" baseline.py --data data/dataset.json --splits data/post_id_divisions.json --items $RD/items_r2_replication.jsonl --out-prefix $RD/runs/lr
  log "R2_REPLICATION START models=${MODELS_[*]} prompts=${PROMPTS_[*]}"
  for m in "${MODELS_[@]}"; do for p in "${PROMPTS_[@]}"; do
    cond $RD/items_r2_replication.jsonl "$m" "$p" "$RD/runs/${m//:/_}_$p.jsonl"
  done; done
  log "QUEUE DONE (r2_replication)"; exit 0
fi

CF=results/e1_counterfactual/items_e1cf.jsonl; MAIN=items_llm600.jsonl
for r in 2 3; do mkdir -p "runs_repeat/rep$r/e1cf" "runs_repeat/rep$r/main"
  "$P" env_manifest.py --out "runs_repeat/rep$r/manifest_queue_$(date +%Y%m%d_%H%M%S).json" --note "repetition $r (queue)"; done
"$P" env_manifest.py --out "runs_ablation/manifest_queue_$(date +%Y%m%d_%H%M%S).json" --note "prompt ablation (queue)"

# ---- ./run_queue.sh main : main-run repetitions (4,233 items), one repetition at a time, one model at a time.
# Same items, prompts and uniform setting as run_repeats.sh main; resumable; same battery guard and timing log.
if [ "${1:-}" = main ]; then
  REPS_=(${REPS:-2 3}); MODELS_=(${MODELS:-qwen2.5:7b llama3.1:8b gemma2:9b}); PROMPTS_=(${PROMPTS:-direct evidence})
  log "MAIN REPEATS START reps=${REPS_[*]} models=${MODELS_[*]} prompts=${PROMPTS_[*]}"
  for r in "${REPS_[@]}"; do for m in "${MODELS_[@]}"; do for p in "${PROMPTS_[@]}"; do
    cond $MAIN "$m" "$p" "runs_repeat/rep$r/main/${m//:/_}_$p.jsonl"
  done; done; done
  log "QUEUE DONE (main repeats)"; exit 0
fi

log "QUEUE START (one model at a time)"
# ---- Qwen2.5 ----
cond $MAIN qwen2.5:7b abl_quote_first runs_ablation/qwen2.5_7b_abl_quote_first.jsonl
cond $MAIN qwen2.5:7b abl_quote_only  runs_ablation/qwen2.5_7b_abl_quote_only.jsonl
for p in direct evidence; do cond $CF qwen2.5:7b $p runs_repeat/rep2/e1cf/qwen2.5_7b_$p.jsonl; done   # already complete: no-op
for p in direct evidence; do cond $CF qwen2.5:7b $p runs_repeat/rep3/e1cf/qwen2.5_7b_$p.jsonl; done
# ---- Llama 3.1 (E1-CF repetitions only) ----
for r in 2 3; do for p in direct evidence; do cond $CF llama3.1:8b $p runs_repeat/rep$r/e1cf/llama3.1_8b_$p.jsonl; done; done
# ---- Gemma 2 ----
for r in 2 3; do for p in direct evidence; do cond $CF gemma2:9b $p runs_repeat/rep$r/e1cf/gemma2_9b_$p.jsonl; done; done
cond $MAIN gemma2:9b abl_quote_first runs_ablation/gemma2_9b_abl_quote_first.jsonl
cond $MAIN gemma2:9b abl_quote_only  runs_ablation/gemma2_9b_abl_quote_only.jsonl
log "QUEUE DONE"
