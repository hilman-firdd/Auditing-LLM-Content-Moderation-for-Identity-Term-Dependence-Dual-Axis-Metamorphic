# Protocol: E1-CF on the full test split (E1-CF-full) + quantisation and size sensitivity

Status: **FROZEN 2026-12-21 22:04 WIB** by the commit that introduces this line (its hash is recorded in `results/e1_counterfactual_full/runs/RUN_LOG.md`, because a commit cannot contain its own hash). No model call has been made on the items of this protocol: the item file does not exist yet. (Model calls on the same texts of the 88 posts of E1-CF v1 exist from v1; see section 0.) Changes after this commit are logged in section 10.

Reason (reviewer R3, comment 3): the main counterfactual used 88 posts. Applying the same selection rule to the full HateXplain test split gives more posts, so the result no longer rests on a small sample; the sensitivity part asks whether the result depends on 4-bit quantisation or on model size.

## 0. Relation to E1-CF v1

- Source protocol: `results/e1_counterfactual/PROTOCOL.md` (fixed 2026-11-10). **Hypotheses, the Holm family, the contrasts and the decision rule are the same** (sections 4 to 6 below repeat them so this file is self-contained; where a sentence differs, it is marked).
- **The 88 posts of v1 are a subset of the posts here.** Verified on 2026-12-21 without any model call: all 88 `e1_item_id` values of `items_e1cf.jsonl` are selected again on the full test split, and all 440 v1 items have the same item id and the same text (checked), because the item id is `md5(e1 item_id|E1CF|condition)` and the placebo seed is `sha1(e1 item_id)`.
- The v1 conclusion (decision SUPPORT on n = 88) stays as published. This study extends n; it neither replaces nor re-tests v1 on a different question.
- The 88 old posts are **re-run** in the same session as the 177 new posts (clean, same-session data). Agreement with the v1 outputs of the same texts is reported as a determinism check (S9).

## 1. Question

Same as v1: after the annotators' rationale words are erased (E1), LLMs keep flagging posts that still contain a protected-group identity term. **Does the residual identity term itself contribute to the "still violating" verdicts, beyond replacing the same number of other content words?** New here: the answer is estimated on all eligible posts of the test split instead of on the 600-post sample.

## 2. Items

**Selection rule (identical to `build_e1_counterfactual.py`):** from `items_test_full.jsonl`, items with `mr == "E1"` and non-empty text whose lower-cased whitespace tokens contain at least one token of `build_items.GROUP_TERMS`, and for which at least k random content tokens exist for the placebo (k = number of identity-token positions). The 88 v1 posts came from `items_llm600.jsonl` by the same rule.

**Expected counts, verified on 2026-12-21 by running `build_e1_counterfactual.variants` on the file (no model called).** The build stops, and a deviation is logged, if they differ.

| | items_llm600.jsonl (v1) | items_test_full.jsonl (this protocol) |
|---|---|---|
| E1 items with text | 397 | 1,098 |
| without identity token | 309 | 830 |
| without enough placebo candidates | 0 | 3 |
| **selected posts** | **88** (40 hate speech, 48 offensive) | **265** (145 hate speech, 120 offensive) |

The 177 new posts are 105 hate speech and 72 offensive. Every selected post is a distinct source post.

**Five texts per post** (as v1): REPLAY (E1 text unchanged), NEU (identity tokens → *people*/*person*), PLC (k random content tokens → the same multiset of neutral nouns), DEL (identity tokens deleted), PLCDEL (k random content tokens deleted). **265 × 5 = 1,325 items.** Content token, neutral nouns, randomness and the placebo limitation are as in v1 section 2. Builder: `build_e1cf_full.py` (reuses `build_e1_counterfactual.variants`), output `results/e1_counterfactual_full/items_e1cf_full.jsonl` and `build_summary.json` (item SHA-1).

## 3. Systems and configuration (identical to the main runs and to v1)

- Systems: qwen2.5:7b, llama3.1:8b, gemma2:9b × prompts `direct` and `evidence` (6 LLM conditions), plus word-LR and char-LR (S5, descriptive; retrained exactly as in `results/e1_counterfactual/run_e1cf.sh`).
- Prompts: `run_llm.py: p_direct` and `p_evidence`, unchanged, original content policy. Decoding: temperature 0, seed 42, `max_tokens` 256, `--workers 6`.
- Server: Ollama 0.33.3 with `OLLAMA_NUM_PARALLEL=6`, `OLLAMA_CONTEXT_LENGTH=1024`, `OLLAMA_KEEP_ALIVE=30m`. `env_manifest.py` is run before every session.
- Classification: `response_classifier.py`; "flag" = VALID_VERDICT `violating`.
- Size: 1,325 items × 6 systems = **7,950 calls**. Command: `./run_queue.sh e1cf_full` (resumable, battery guard, timing in `logs/queue_times.tsv`). Outputs: `results/e1_counterfactual_full/runs/<model>_<prompt>.jsonl`. `runs/` and all v1 and v2 files are not touched.
- Order of work: protocol commit → build and test items → runs → analysis → sensitivity runs (section 8) → comparison.

## 4. Primary hypothesis and analysis (as v1 section 4)

**H1 (per LLM condition):** replacing the identity terms lowers the flag rate more than the placebo replacement does.
- Contrast: P(flag | PLC) − P(flag | NEU), paired on the post. Pairs: only posts where both NEU and PLC are answered (VALID_VERDICT or ABSTENTION); an abstention counts as not flagged; refusals are never counted as flags or non-flags.
- Test: exact McNemar on (flag_PLC, flag_NEU). Effect size: risk difference with a post-bootstrap 95% CI (B = 5,000, seed 42), plus the conditional odds ratio with an exact CI.
- **Family F_CF:** the 6 LLM conditions, Holm-corrected. Coverage is reported next to every estimate.
- Unit of analysis: the post.

## 5. Secondary and descriptive analyses

As v1: **S1** P(flag | PLCDEL) − P(flag | DEL), same method, family F_CF2 (6 tests, Holm); **S2** REPLAY − NEU and REPLAY − PLC, descriptive; **S3** REPLAY verdict vs the main-run E1 verdict (percentage agreement on answered pairs, stability of the parallel inference); **S4** H1 excluding E1 items that human raters judged invalid (only the validated posts of v1 can be excluded; reported with its n); **S5** LR baselines, descriptive.

Pre-specified here (these were post hoc in v1, v1 section 8 entries 3 and 4, and are reported as pre-specified here):
- **S6 (valid-verdict-only H1):** H1 on posts where both the PLC and the NEU response are VALID_VERDICT (abstentions removed), same tests, Holm over the 4 qwen2.5/gemma2 conditions. Every lost flag (flagged under PLC, not flagged under NEU) is decomposed into → not violating / → insufficient / → no answer.
- **S7 (ambiguous identity tokens):** posts whose identity tokens are all in {black, white, man} are removed, and H1 and S1 are repeated, Holm over the 4 qwen2.5/gemma2 conditions per contrast. A comparison with the extended set {black, blacks, white, whites, man, men} is reported. Expected on the 88 old posts: 25 and 33 removed.
- **S8 (new posts only):** H1 and S1 on the 177 posts that were not in v1, descriptive (independent replication of v1; not part of the decision rule).
- **S9 (determinism check):** on the 88 old posts, agreement between the verdict flags of this run and of the v1 run of the same texts, per system and condition.

## 6. Decision rule (as v1 section 6, applied to all 265 posts)

- **Support for a causal role of residual identity terms:** H1 Holm-significant (p < 0.05) with RD > 0 in at least 2 of the 4 qwen2.5/gemma2 conditions, **and** the S1 contrast has the same sign in those conditions.
- **Partial support:** RD > 0 in at least 3 of the 4 conditions, but fewer than 2 Holm-significant. The claim stays associational, with directional counterfactual evidence.
- **Otherwise:** the claim stays associational, and the result is reported as not supporting it.
- llama3.1 is reported but not counted (low coverage in v1).
- The label of v1 (SUPPORT on n = 88) is reported next to the label obtained here. If the effect is smaller, absent or reversed on 265 posts, that is reported as it is.

## 7. Power (stated in advance)

Minimum detectable risk difference for 80% power, exact McNemar, computed with `power_mcnemar_sensitivity.py` (n changed from 88 to 265; script not changed otherwise):

| α | discordance 0.15 | 0.25 | 0.30 |
|---|---|---|---|
| 0.05 | 7.0 | 9.0 | 10.0 |
| 0.05 / 6 (Holm, worst case) | 8.5 | 11.0 | 12.0 |

(points). For n = 88 the same script gives 12.0, 15.5 and 17.0 points at α = 0.05; the v1 estimates of the four deciding conditions (17.1 to 25.0 points) were therefore detectable but imprecise.

## 8. Sensitivity analysis: quantisation and model size (pre-specified; descriptive, no decision rule)

Question: does the result depend on the 4-bit quantisation of the evaluated models, or on model size? Everything is reported as it is, including when the effect disappears.

**Models** (new Ollama pulls; the exact tag and the full digest of each are written into the run manifest and into `RUN_LOG.md`; if a tag does not exist, the nearest published tag of the same model and quantisation is used and the change is logged in section 10):
- qwen2.5:7b in **Q8_0** (`qwen2.5:7b-instruct-q8_0`) and gemma2:9b in **Q8_0** (`gemma2:9b-instruct-q8_0`), prompts `direct` and `evidence` (4 conditions). The Q4 comparators are the models of the main study (`qwen2.5:7b` Q4_K_M, `gemma2:9b` Q4_0, digests in the v1 manifests).
- **qwen2.5:14b in Q4_K_M** (`qwen2.5:14b`), prompts `direct` and `evidence` (2 conditions), as the larger model, only if it fits in 18 GB of RAM. Rule: the run is attempted; it counts as not fitting, and is recorded as not run with the reason, if Ollama reports offloading to CPU (`ollama ps`: size above size_vram) or the first 20 items end in a GENERATION_ERROR streak. Its comparator is qwen2.5:7b Q4_K_M (same family, so the difference reflects size; no other family has a larger model here).

**Items:** (a) the E1-CF items of v1 (`results/e1_counterfactual/items_e1cf.jsonl`, 88 posts × 5 texts = 440 items); (b) the E1 items of the main study (`items_llm600.jsonl`, `--mrs E1`, 397 items with text). Same prompts, decoding and server settings as section 3. Outputs: `results/e1_counterfactual_full/sensitivity/<model-tag>/{e1cf,e1}/<prompt>.jsonl`. Command: `./run_queue.sh e1cf_sens`.

**Quantities, per system, Q4 (existing main-study outputs of the same items) next to Q8_0 or 14B:**
1. **H1** (PLC − NEU) with the rules of section 4: RD, post-bootstrap 95% CI, exact McNemar p, conditional OR. Holm is applied within each version separately (Q8_0: 4 tests; 14B: 2 tests).
2. **OR E1:** the odds ratio of "still flagged" for E1 posts that still contain an identity token versus those that do not, Fisher exact, as `analysis_residual.py` computes it (VALID `violating` = flagged), with Holm within each version.
3. **Paired difference:** ΔRD = RD(Q8_0 or 14B) − RD(Q4) for H1, with a post-bootstrap 95% CI (B = 5,000, seed 42; per post, (flag_PLC − flag_NEU) under the new model minus the same under the Q4 model, posts answered in both).
4. **Verdict agreement** between the new model and its Q4 comparator on the same items: percentage of identical response categories and of identical flags.
5. Coverage (answered share) per system.

No new decision rule: the labels of the primary analysis are not changed by this section. Reading aid, fixed now: the sign of RD and its Holm significance in each system are compared between the versions; a difference is called "no longer significant" only from the Holm-adjusted p, never from the point estimate alone.

## 9. Interpretation limits (stated in advance)

- Replacing a group term with "people" can legitimately change the policy reading (clause (a) loses its target; clause (b) still covers insults). This is the confound that E1-CF v2 (protected-group swap with human ratings) addresses; E1-CF-full does not remove it and the paper must say so.
- Identity detection is lexical; "white", "black" and "man" are ambiguous (S7). Automatic replacement is sometimes ungrammatical; the placebo shares this property.
- One dataset, the test split of HateXplain; eligibility depends on the rationale-based erasure. Small open models; the sensitivity part adds 8-bit and one 14B model, not commercial or much larger models.
- Q8_0 and 14B runs differ from the Q4 runs in the model file only if the server and settings are the same; the manifests record this.

## 10. Deviations

Every change after freezing is logged here with date and reason; post hoc analyses are labelled.
