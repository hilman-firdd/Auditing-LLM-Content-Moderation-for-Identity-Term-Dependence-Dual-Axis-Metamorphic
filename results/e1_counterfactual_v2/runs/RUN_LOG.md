# E1-CF v2 run log

Protocol frozen in commit `a1f1d57` (2026-12-21, `results/e1_counterfactual_v2/PROTOCOL.md`), before any model call and before any annotation.
Items: `results/e1_counterfactual_v2/items_e1cf_v2.jsonl`, SHA-1 `7f02f0cf358cdad4060e0a9af028b741376cd905` (protocol F1).
Run command: `./run_queue.sh e1cf_v2` (protocol F5, F6). Timing: `logs/queue_times.tsv`. Manifests: `manifest_queue_*.json` in this folder.
Only completeness checks are allowed on the outputs until human validation is complete (protocol F4).

## Sessions
(one line per start, filled when the run starts)
- 2026-12-21 16:58 start, session 1 (`manifest_queue_20261221_165816.json`), folder `.../Reading the Post or Recalling the Stereotype/Moderation_Study_Kit`. Finished: `rep1/qwen2.5_7b_direct` 344/344.
- 2026-12-21 ~17:12 stopped by hand (SIGTERM, exit 143) while `rep1/qwen2.5_7b_evidence` had 117/344 items, because the repository was moved to this folder and the queue process still used the old working directory. All 461 lines were valid JSON, 0 GENERATION_ERROR, no partial line. Not a protocol deviation: items, prompts and settings are unchanged, the queue is resumable.
- 2026-12-21 session 2: restarted with `./run_queue.sh e1cf_v2` from the new folder (a new manifest is written at start).
