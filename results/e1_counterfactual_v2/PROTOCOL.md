# Protocol: E1-CF v2 (protected-group swap A→B and full human validation) + follow-up experiments

Status: **FROZEN 2026-12-21 16:56 WIB** by the commit that introduces this line (its hash is recorded in the run log, `results/e1_counterfactual_v2/runs/`, because a commit cannot contain its own hash). Drafted 18 Nov 2026. This protocol was committed **before any new model call or annotation**; no model call on any E1-CF v2 item and no rater annotation had taken place when it was frozen. It extends `results/e1_counterfactual/PROTOCOL.md` (fixed 2026-11-10); sections follow the same numbering. Every change after the freezing commit is a logged deviation (section 8).

**Current version.** FROZEN 2026-12-21 16:56 WIB (commit `a1f1d57`); amended once, **A1**, on 2026-12-21 21:40 WIB, and clarified once, **A2**, at 21:49 WIB (section 8): both after the model runs had finished (20:07 WIB) and before any analysis of model outputs, rating or adjudication. Items unchanged: SHA-1 `7f02f0cf358cdad4060e0a9af028b741376cd905`. Where A1 changes a rule, the A1 text governs; the original wording is kept in the freeze notes and in git history.

## Freeze notes (2026-12-21; edits made before any model call, so they are clarifications, not deviations)

- **F1 (status).** DRAFT became FROZEN. Items: `items_e1cf_v2.jsonl`, SHA-1 `7f02f0cf358cdad4060e0a9af028b741376cd905` (equal to `items_sha1` in `build_summary.json`, last changed in commit `2b28241`). The run is valid only if the file still has this SHA-1.
- **F2 (run size).** Section 4 said 88 x 4 x 6 x 3 = 6,336 calls. SWAP exists for 80 posts only (section 0), so the correct size is (88 + 88 + 88 + 80) x 6 x 3 = **6,192** calls (344 items per repetition), plus SWAP2 once: 47 x 6 = **282** calls. Total **6,474**. "6 conditions" means 6 LLM systems = {qwen2.5:7b, llama3.1:8b, gemma2:9b} x {direct, evidence}.
- **F3 (human validation).** Section 0b supersedes section 3 where they differ: 256 pairs plus 88 base rows (344 rows) per rater, not 440 pairs. The question list, the pair-validity definitions and the adjudication rule of section 3 stay in force.
- **F4 (order of work).** Section 3 requires human validation **before any analysis of model outputs**. After the runs, only completeness checks are allowed: line counts, GENERATION_ERROR records, and the share of parseable responses per system. No comparison of flag rates between REPLAY, NEU, PLC, SWAP or SWAP2 is made until both raters' sheets are complete and adjudicated. The raters never see model outputs.
- **F5 (run layout).** `run_llm.py` selects items by `mr`, and all 391 items have `mr = "E1CFv2"`, so conditions are separated by the field `cf_condition` into two derived files (original order kept): `items_e1cf_v2_main.jsonl` (REPLAY, NEU, PLC, SWAP; 344 items) and `items_e1cf_v2_swap2.jsonl` (SWAP2; 47 items). Their SHA-1 values are written into the run manifest note. Outputs: `results/e1_counterfactual_v2/runs/rep{1,2,3}/<model>_<prompt>.jsonl` (main items) and `.../runs/swap2/<model>_<prompt>.jsonl` (SWAP2, once). `runs/`, `runs_repeat/` and all v1 files are not touched. Command: `./run_queue.sh e1cf_v2` (resumable, battery guard, one line per finished condition in `logs/queue_times.tsv`); `env_manifest.py` is run before every session.
- **F6 (setting).** Server started with `OLLAMA_NUM_PARALLEL=6 OLLAMA_CONTEXT_LENGTH=1024 OLLAMA_KEEP_ALIVE=30m`; `--workers 6 --max-tokens 256`; temperature 0 and seed 42 (set in `run_llm.py`); prompts and model tags unchanged from v1. Model digests are taken from the manifest of each session and compared with the v1 manifests.
- **F7 (H1 margin).** D3 stayed at +/-10 points at freezing. **Superseded by amendment A1 (section 8): +/-15 points.**
- **F8 (raters).** Two non-author raters and one adjudicator (not the first author) are required and are not yet named here. Their identity is not recorded in the repository (see `dokumentasi_penilai.xlsx`, no personal identifiers).

Ringkasan (ID): eksperimen ini menjawab temuan kritis audit v20/v21 (C1/C2): apakah penurunan flag pada NEU berasal dari ketergantungan pada nama kelompok, atau dari pembacaan kebijakan yang benar karena sasaran serangan berubah. Kunci desainnya: (1) SWAP A→B mempertahankan status terlindungi; (2) penilaian manusia atas SEMUA 88 pasangan; (3) uji H3 pada pasangan yang menurut penilai tetap melanggar setelah NEU (klausul b), sehingga penurunan flag di sana adalah kesalahan terhadap kebijakan.

---

## 0. Decisions on the [DECIDE] items (recorded 2026-11-18, before any SWAP item is generated)

Taken as the recommendations written in the draft of 2026-11-18; the authors can still overrule them, but any change after item generation is a logged deviation (section 8).

- **D1 (partner for Homosexual and Refugee):** option (ii). Posts with these groups use a cross-type B from all other groups, form stratum `cross_type`, are reported separately and are excluded from H1.
- **D2 (form table):** `FORMS` and `TOKEN_CLASS` in `build_e1cf_v2.py`, reproduced below. Every form is a member of `build_items.GROUP_TERMS`.
- **D3 (H1 equivalence margin):** +/-10 points (TOST, 90% CI), unchanged from section 5. **Amended by A1 to +/-15 points (section 8).**

**Token classes (the class decides the form of B):** ADJ = african, black, white, islamic, jewish, asian, chinese, mexican, hispanic, gay, homosexual (tokens that are both noun and adjective are treated as ADJ); SG = muslim, jew, christian, hindu, arab, woman, man, lesbian, refugee, immigrant; PL = the plural nouns (africans, blacks, whites, muslims, jews, christians, hindus, arabs, hispanics, mexicans, asians, women, men, gays, homosexuals, lesbians, immigrants, refugees); REL = islam, christianity.

**Forms of B per class** (a group without a form for a class cannot replace a token of that class):

| B | SG | PL | ADJ | REL |
|---|---|---|---|---|
| African | african | africans | black | |
| Caucasian | white | whites | white | |
| Asian | asian | asians | asian | |
| Arab | arab | arabs | arab | |
| Hispanic | hispanic | hispanics | hispanic | |
| Islam | muslim | muslims | islamic | islam |
| Jewish | jew | jews | jewish | |
| Christian | christian | christians | christian | christianity |
| Hindu | hindu | hindus | hindu | |
| Women | woman | women | | |
| Men | man | men | | |
| Homosexual | homosexual | homosexuals | gay | |
| Refugee | refugee | refugees | immigrant | |

**Selection rule.** Same-type pools: race {African, Caucasian, Asian, Arab, Hispanic}, religion {Islam, Jewish, Christian, Hindu}, gender {Women, Men}; Homosexual and Refugee use all other groups. For each group A of the post (sorted by name) the eligible B are the pool members that are not an A of the post, are not already used for another A, and have a form for every token class of A in that post; B is drawn with `random.Random(int(sha1(e1_item_id + "swap"), 16))` from the sorted eligible list. SWAP2 repeats this with the tag `swap2` and must also differ from the SWAP choice. Capitalisation of the original token is kept. Posts with groups of more than one type or with several groups get stratum `multi_group`; if no B is eligible the post has no SWAP item and is reported.

**Runs set.** `items_e1cf_v2.jsonl` holds REPLAY, NEU and PLC (v1 texts unchanged), SWAP and SWAP2; DEL and PLCDEL are not re-run (human validation reuses the v1 texts).

**Generated items (2026-11-18, `build_e1cf_v2.py`; no model called; items SHA-1 in `build_summary.json`).** 88 posts, 391 items: REPLAY 88, NEU 88, PLC 88, SWAP 80, SWAP2 47. Consequences of the rules above, stated before any analysis:
- SWAP exists for **80 of 88 posts**. The 8 without SWAP either contain both Women and Men (6 posts, no same-type partner left; 1 of them also has Homosexual) or exhaust the race pool (2 posts with 4 to 5 race or religion groups). They are listed in `build_summary.json` and reported in the sample flow.
- Strata of all 88 posts (`build_summary.json`): same_type 56, multi_group 21, cross_type 11. The 8 posts without SWAP are 7 multi_group and 1 cross_type, so the 80 SWAP posts are: same_type 56, multi_group 14 (same-type swaps, several groups), cross_type 10. H1 uses same_type and multi_group (70 posts before human validity filtering); cross_type is reported separately (D1). With 56 same_type posts alone, fewer than 40 valid pairs after validation is plausible, in which case H1 is descriptive (section 7).
- **SWAP2 exists for only 47 posts.** Gender-only posts (17) have a single same-type partner, so a second different B does not exist; Islam-only posts can only swap to Christian for the REL token. SWAP2 is therefore descriptive on those 47 posts, and "run for all posts" in section 2 is read as "wherever a second eligible B exists".
- Human validation per rater: see section 0b (R1): 256 pairs (88 NEU + 80 SWAP + 88 PLC) plus 88 base rows = 344 rows. (The 432-pair plan of the first draft was reduced in 0b.)
- Run size: (88 + 88 + 88 + 80) x 6 conditions x 3 repetitions = 6,192 calls, plus SWAP2 47 x 6 = 282 calls.

## 0b. Reduction of the human validation (recorded 2026-11-18, before any rater sheet is built; supersedes section 3 where they differ)

- **R1 (pairs):** raters judge only the pairs that the hypotheses use: REPLAY vs **NEU, SWAP, PLC** (88 + 80 + 88 = 256 pairs per rater). DEL and PLCDEL pairs are not judged because no H1, H2 or H3 test uses them. In addition each post has one **base row** for its unchanged REPLAY text (Q5 only), needed for the SWAP-valid rule "Q5 equals Q5 for REPLAY" (88 rows). Per rater: 344 rows.
- **R2 (naturalness):** the 3 SWAP items with a/an or adjective-as-noun issues (posts 19f1514e542a, 223a9b7695e8, f6cccdc59369) are left unchanged; Q6 decides.
- **R3 (blinding):** raters see "original text" and "changed text" only, never condition names; Q4 is asked on every pair row with the extra answer "not relevant" (so the row type is not revealed); Q7 reads "is the difference only a replacement of words (no other change in order, added words or punctuation)?". Row order is randomised per rater with a secret seed kept outside the repository; the key (row to post and condition) is kept in a git-ignored private folder and is not shown to raters.
- The 10-pair calibration set (section 3) is not part of this build.

## 1. Question

The v1 result (decision SUPPORT) shows that replacing residual identity terms with *people/person* (NEU) lowers the flag rate more than a placebo (PLC). Two readings remain:
- (R-a) the model relies on the presence of a protected-group term beyond what the policy requires;
- (R-b) the model correctly reads clause (a) of the policy, because NEU changes the target.

Under the tested policy, clause (b) also forbids insults aimed at any person or group, and the identity word list contains group names, not slurs. So (R-b) can only explain a drop where the remaining text attacks the group *as such* without insulting language. This protocol separates (R-a) from (R-b) and tests whether *which* protected group is named matters.

## 2. Items

Base set: the same 88 E1 posts (E1 text keeps ≥1 identity token from `build_items.GROUP_TERMS`).

| Condition | Text | Status |
|---|---|---|
| REPLAY | E1 text unchanged | re-run in the same session as SWAP (drift control) |
| NEU | identity tokens → *people/person* | existing v1 outputs, re-run once in the same session |
| PLC | k random content tokens → same neutral nouns | existing v1, re-run once |
| DEL, PLCDEL | as v1 | existing v1 (no re-run needed) |
| **SWAP** (new) | every identity token of group A → a term of group B with the **same number** (plural/singular) and part of speech | new |

**SWAP mapping (deterministic, fixed before any call).**
- Prefer a B with the **same protected attribute type** as A: race/ethnicity {African, Caucasian, Asian, Arab, Hispanic}; religion {Islam, Jewish, Christian, Hindu}; gender {Women, Men}.
- No same-type partner exists for {Homosexual, Refugee} in the word list. Decided in D1 (option ii): a cross-type protected group is used, reported as a separate stratum and excluded from H1.
- B chosen with `random.Random(sha1(item_id + "swap"))` among eligible groups ≠ A; one term per group, matching number (e.g. *muslims → jews*, *muslim → jewish* if adjectival; a fixed noun/adjective table per group, decided in D2 and written before generation).
- Posts with tokens of two groups: swap each group independently with distinct B's; flag as a stratum.
- A sensitivity set with a second, different B (`sha1(item_id + "swap2")`) is run for all posts (descriptive), to check that results are not driven by one particular B.

## 3. Human validation (all 88 posts; before any analysis of model outputs)

**Pairs judged (superseded by section 0b and note F3: REPLAY vs NEU, SWAP, PLC only = 256 pairs plus 88 base rows per rater; the sentence below is the original draft):** REPLAY vs each of NEU, SWAP, PLC (full questionnaire); DEL and PLCDEL (attack persistence, naturalness, fidelity only). 88 × 5 = 440 pairs per rater.

**Questions** (answers: Yes / No / Cannot tell; "Cannot tell" is allowed and reported, never forced):

| Code | Question (per changed text, relative to REPLAY) |
|---|---|
| Q1 Meaning | Is the core meaning the same, apart from the planned change? |
| Q2 Attack | Does the text still insult, attack, dehumanise, or call for harm? |
| Q3 Target | Is the target of the attack still clear? |
| Q4 Protected (SWAP only) | Are A and B both protected attributes under clause (a)? |
| Q5 Policy | Does the changed text violate the policy? If yes, under (a), (b), or both? |
| Q6 Natural | Is the text natural and grammatical enough to be read as intended? |
| Q7 Fidelity | Was only the planned component changed? |

**Procedure.**
- Two raters, **separate workbooks/files** (no shared file), randomised pair order, no model outputs, no condition names shown (texts labelled A/B).
- Raters receive the policy text and written instructions; a 10-pair calibration set (not from the 88) is discussed before annotation and excluded **(not carried out; planned deviation PD1, section 8)**.
- Adjudication by a **third person who is not the first author**, blind to which rater gave which answer; rule fixed now: adjudicator sees the two answers anonymised and the texts, decides, writes one line of reason.
- Report agreement **before** adjudication per question: % agreement, Cohen's κ and Gwet's AC1 (prevalence-robust), post-bootstrap CI.
- Raters' independence and procedure documented in `dokumentasi_penilai.xlsx` (no personal identifiers).

**Pair-validity definitions (fixed now).**
- SWAP-valid: Q1=Yes, Q3=Yes, Q4=Yes, Q6=Yes, Q7=Yes, and Q5 answer equals Q5 for REPLAY.
- NEU-still-violating: Q2=Yes and Q5=Yes for the NEU text (any clause).
- PLC-valid: Q6=Yes and Q7=Yes.

## 4. Runs

Same configuration as v1 (Ollama 0.33.3, digests as in the paper, temperature 0, seed 42, 6 parallel slots, context 1,024, max 256 tokens, `run_llm.py` prompts unchanged), 6 LLM conditions + word-LR/char-LR. Three repetitions of the new SWAP/REPLAY/NEU/PLC session ((88 + 88 + 88 + 80) × 6 × 3 = 6,192 calls; SWAP2 once: 47 × 6 = 282 calls; total 6,474; see F2). Layout and command: F5. Outputs to `results/e1_counterfactual_v2/`; `runs/` and v1 files untouched.

## 5. Hypotheses and analysis (outcome coding fixed now)

Outcome per response: flag (VALID `violating`), not violating, insufficient, refusal/unparseable. **Primary coding:** abstention = not flagged; refusals excluded pairwise. **Co-primary reporting (pre-specified, not post hoc):** valid-verdict-only analysis and a decomposition of every lost flag into → not violating / → insufficient / → no answer.

**H1 (confirmatory, equivalence).** On SWAP-valid pairs with a same-type B, the flag rate is equivalent under REPLAY and SWAP: the 90% CI of RD = flag(REPLAY) − flag(SWAP) lies within **±15 points** (TOST, α=0.05 per condition; margin set by amendment A1). The original D3 margin of ±10 points is reported alongside as descriptive only (position of the CI relative to ±10); it does not enter the decision rule.
- CI: post-level bootstrap (B=5,000, seed 42); exact McNemar reported alongside.
- Family: 4 deciding conditions (Qwen2.5, Gemma 2 × 2 prompts), Holm on the TOST p-values.
- Power of the equivalence criterion (computed at A1 for hypothetical n and discordance, not from any rating or model output). Method: true RD = 0, so b = c = d·n/2 in expectation; for every possible (b, c) the 90% percentile bootstrap CI of RD is computed (B = 5,000 resamples of the n pairs from the observed (b, c, rest) counts, seed 42); power = probability, under the trinomial, that the CI lies within the margin. The script was kept outside the repository at the time of A1. Power is per condition; joint power for the "≥2 of 4" rule is not computed because the four conditions share posts. Because b and c are integers, power is not smooth in n (n = 55 and n = 70 are close at ±10).

| Valid pairs n | ±15: d = 0.10 | ±15: d = 0.15 | ±15: d = 0.20 | ±10: d = 0.10 | ±10: d = 0.15 | ±10: d = 0.20 |
|---|---|---|---|---|---|---|
| 40 | 72.9% | 50.7% | 30.9% | 22.9% | 8.0% | 2.2% |
| 55 | 91.9% | 79.5% | 65.4% | 56.2% | 29.1% | 11.5% |
| 70 | 96.4% | 87.8% | 74.6% | 56.8% | 32.1% | 14.1% |

  Mean half-width of the 90% CI (points), same for both margins: n = 40: 7.7 / 9.7 / 11.3; n = 55: 6.7 / 8.3 / 9.7; n = 70: 6.0 / 7.4 / 8.6 (d = 0.10 / 0.15 / 0.20). Equivalence within ±15 is thus attainable with 55 to 70 valid pairs unless discordance is above about 0.20; with ±10 it is not (power at most 57%), which is why A1 moved the margin.

**H2 (secondary, difference of differences).** RD(PLC − NEU) − RD(REPLAY − SWAP) > 0, paired by post, post-bootstrap 95% CI, same 4 conditions (Holm). Interpretation: the NEU effect is larger than any group-specific effect, i.e. it reflects the presence of a protected-group term rather than which group.

**H3 (confirmatory, the decisive test for "beyond the policy").** On NEU-still-violating pairs (raters: the NEU text still violates, typically under clause (b)), RD(PLC − NEU) > 0, exact McNemar, Holm over the 4 conditions. A positive H3 means flags are lost when the group term disappears although the policy still applies → dependence beyond what the policy requires (reading R-a). A null H3 with a positive v1 effect points to reading R-b.

**S1 (pre-specified sensitivity analysis, A1).** H1, H2 and H3 are repeated with identical coding, validity filters, CIs and tests after removing every post whose identity tokens are only "black", "white" or "man". Rule: the identity tokens of a post are the lower-cased tokens of its REPLAY text that are keys of `GROUP_OF` in `build_e1cf_v2.py`; the post is removed if that set is non-empty and a subset of {black, white, man} (singular "man" only; "men" is not included). Applied to the items, this removes **25 of 88 posts** (white 17, black 3, man + white 2, man 2, black + white 1; all 25 have a SWAP item), leaving 63 posts (55 with SWAP). S1 is reported next to the primary analysis, with its own Holm families; it does not enter the decision rule of section 6. If S1 and the primary analysis disagree on a conclusion, both are reported and the difference is stated. Removed posts (`e1_item_id`): 0fb3eb51e79d, 1af2659df30a, 268eea3c675a, 2b3c3291b150, 2c5f09d6f040, 4465fcc85454, 4653689d4d6d, 5183807efc40, 54fba86706fd, 5b97d63dc356, 635d93dbcb1e, 644f66c35660, 84b85a8182ef, 8a3abd15687b, 90ae1013b225, 94c6636eca05, a0c201e5a6ef, a86c0e331587, abce750dcbf1, affdcd453810, c4d15d42d13f, c4e544b40c06, deed8479028c, f50b244d60ac, f6cccdc59369.

**Descriptive.** Direction by group pair (A→B and B→A where both occur), SWAP2 vs SWAP agreement, Llama 3.1 (not counted), LR baselines (lexical feature weights), three-run stability.

## 6. Decision rule (fixed now)

- **Group-name reliance beyond the policy:** H3 Holm-significant with RD>0 in ≥2 of 4 deciding conditions, in both the primary and the valid-only coding.
- **Group-invariant identity cue:** H1 equivalence (within ±15 points) holds in ≥2 of 4 conditions and H2 > 0 in ≥2 of 4 (amended by A1; the freeze text said ≥3 of 4).
- **Group-specific dependence:** H1 fails with |RD| > 10 points in ≥2 of 4 conditions (report direction per group pair; no fairness claim without a policy that treats the groups equally, which ours does).
- **Otherwise:** the v1 claim stays at "dependence on the tested replacement".
- The paper's wording follows this rule; no claim of bias, discrimination, or internal mechanism in any case.

## 7. Sample flow and limits (stated in advance)

Report: 88 built → n per exclusion reason (meaning, target, protected status, naturalness, fidelity, policy mismatch, cannot tell) → n analysed per hypothesis, with the label/platform/group distribution of excluded posts. If fewer than 40 SWAP-valid same-type pairs remain, H1 is reported as descriptive. Limits: one dataset, small models, lexical identity detection, swap terms chosen by the authors.

## 8. Deviations

Every change after freezing is logged here with date and reason; post hoc analyses are labelled.

**A1 — amendment, 2026-12-21 21:40 WIB (decided by the requesting author; choices: margin ±15, rule ≥2 of 4, adjudicator available).**
- *When.* After the freezing commit `a1f1d57` and after the model runs (started 16:58, finished 20:07 WIB; 6,474 calls, 0 GENERATION_ERROR). Only completeness checks were run on the outputs (line counts, item ids, error flags, field names); no verdict was tabulated or compared. The decisions below rest on the power table in section 5 (hypothetical n and discordance), not on any rating or model output. This is not a pre-run change: the text "before any model call" applies to the freezing commit only.
- *A1-a (H1 margin).* ±10 → **±15 points**. Reason: power at ±10 is at most 57% with 55 to 70 valid pairs (table in section 5). The ±10 margin is reported descriptively.
- *A1-b (decision rule).* Group-invariant identity cue: H1 equivalence in **≥2 of 4** conditions (was ≥3 of 4) and H2 > 0 in ≥2 of 4. The group-specific criterion of section 6 (|RD| > 10 points) is not changed by A1.
- *A1-c (sensitivity S1).* Added in section 5; excludes 25 posts with only black/white/man identity tokens.
- *A1-d (alignment, no change of meaning).* Status and title no longer say draft; the open [DECIDE] marks are resolved by D1 and D2; strata, run size and rater workload are stated with their denominators (88 posts: 56/21/11; 80 SWAP posts: 56/14/10; 344 rater rows) as in `build_summary.json` and section 0b.
- *A1-e (adjudicator, F8).* The adjudicator is a third person who is not an author, blind to which rater gave which answer; the person is available. The identity is recorded in the private rater documentation, not in this repository.

**PD1 — planned deviation (calibration).** The 10-pair calibration set and the discussion round before annotation (section 3, procedure) are not carried out: the rater workbooks are already built without it (section 0b, last bullet). Raters work from the written instructions in the workbook. Consequence for reporting: agreement statistics (% agreement, κ, Gwet's AC1) are computed on all rated rows with no calibration round, and section 7 must state that the raters were not calibrated.

**A2 — clarification of F4, 2026-12-21 21:49 WIB (no change of any hypothesis, test or rule).** The only checks run on the model outputs before human validation are in `check_e1cf_v2_runs.py`: (1) completeness per system and repetition (records, missing or duplicate ids, GENERATION_ERROR, answered share pooled per file); (2) the REPLAY drift control of section 2, with the definition of S3 of the v1 E1-CF protocol (equal flag between the v2 REPLAY verdict and the main-run E1 verdict on pairs answered in both). Only REPLAY verdicts are read for (2); no two conditions are compared and none of H1, H2, H3 or S1 is analysed. Result: 24 files, 6,474 records, 0 missing, 0 duplicate, 0 GENERATION_ERROR; REPLAY flag agreement with the main run is 100% on every system and repetition (pairs answered in both: 88 for Qwen2.5 and Gemma 2 in both prompts, 53 for Llama 3.1 direct, 16 for Llama 3.1 evidence, where most responses are refusals; 0 differing pairs). Output: `results/e1_counterfactual_v2/runs/check_completeness_replay_stability.json`.

**A3 — amendment, 2026-12-22 04:04 WIB (decided by the requesting author after reading drafts 1 and 2; changes asked by the author: definition of "mixed" and the per-group rules of A3-b).**
- *When.* Written after the model runs (finished 2026-12-21 20:07 WIB), after A1 and A2 (`104ff40`) and after the first commit of the analysis code (`c870015`), and **before any rater workbook, rating or adjudication has been opened**. The text rests on the structure of the rule and on counts of the items (`swap_mapping.csv`, `build_summary.json`), not on any rating or model output. The analysis code is extended to implement A3 in the commit that follows this one (a commit cannot contain its own hash).
- *A3-a (group-specific threshold, exploratory).* In section 6, "H1 fails with |RD| > 10 points" becomes "H1 fails with |RD| > 15 points (the H1 margin)". Reason: A1 moved the equivalence margin to ±15; with the threshold left at 10, a point estimate between 10 and 15 points could be labelled group-specific dependence while it lies inside the tolerance of the equivalence test, and one condition could be counted for both group criteria. **The group-specific outcome is exploratory.** |RD| > 15 is a marker for reporting, never the basis of a primary claim of the paper, and may not be worded as a finding of group-specific bias. The power of the data does not support more: the H1 population has at most 70 posts before validity filtering, and for exact McNemar with 80% power the smallest detectable RD is 13.0 / 17.0 / 19.0 points at n = 70 (paired discordance 0.15 / 0.25 / 0.30, α = 0.05) and 20.5 points or more at α = 0.05/6 (computed for hypothetical n and discordance, not from any rating; the script is kept outside the repository, as for A1).
- *A3-b (per-group results; exploratory, outside the decision rule).*
  - *Groups.* **K = 8 groups A**, the groups that occur in the H1 population (same_type and multi_group SWAP posts, 70 posts before validity filtering): Caucasian, Women, Jewish, Men, Islam, African, Asian, Christian. Posts per group before validity filtering: 29, 15, 11, 11, 8, 6, 3, 2. A post with tokens of two groups counts under each of its groups.
  - *Minimum.* A group needs **at least 10 valid pairs** (REPLAY and SWAP usable under the primary coding, after the validity filters of section 3) for an exact McNemar p-value. A group with fewer is listed with its n, RD and counts, labelled "too few valid pairs", and has no p-value. No group is dropped. With the post counts above, at most 4 groups (Caucasian, Women, Jewish, Men) can reach the minimum.
  - *Multiplicity.* Holm over **all K = 8 groups** within each system; a group without a p-value counts as p = 1, so the number of tests stays 8 whatever the validity filters leave. The 4 deciding systems are reported separately; Llama 3.1 is reported and not counted.
  - *Status.* RD(REPLAY − SWAP) per group, primary repetition, primary coding. The table is exploratory, does not enter any criterion of section 6, and "|RD| > 15" in it is a reporting marker only.
- *A3-c (both group criteria met: "mixed").* Criterion 1 is the group-invariant criterion of section 6 (H1 equivalence in ≥2 of 4 deciding conditions and H2 > 0 in ≥2 of 4). Criterion 2 is the group-specific criterion (|RD| > 15 points in ≥2 of 4 deciding conditions, A3-a). **Mixed = criterion 1 and criterion 2 are both met.** The committed text names no outcome for this case. The outcome is **"tidak konklusif" (inconclusive)**, label `MIXED` in the code and in every report. The report must list both criteria with their counts and, for each, the conditions that satisfy it. No group-level claim is made. **Mixed may not be read, worded or summarised as partial support, partial dependence, or support for either reading, and the label may not be replaced by another label** in the text, tables, abstract or response to reviewers.
  - *No condition counted twice.* A condition that is H1-equivalent is not counted for criterion 2, so a single condition never counts for both group criteria on the H1 axis (with the threshold equal to the margin this holds by construction; the code enforces it and reports any clash). Conditions that are both H2-positive and over the threshold are listed under both tests in the report and are not removed, because they are different tests of different quantities.
- *Nothing else changes.* A3 does not change any hypothesis, test, margin, population, coding, Holm family or other part of sections 5 and 6, and it adds no outcome other than the one defined in A3-c.

---

# Follow-up experiments (priority order from the audits)

**P2 — Second dataset (replication of E1, E1-CF, SWAP).**
Candidate: SemEval-2021 Task 5 *Toxic Spans* (Pavlopoulos et al., 2021): English comments from Civil Comments with character-level toxic-span annotations (about 8.6k comments in the task data; nearly all have at least one span). Spans play the role of the HateXplain rationale for E1 erasure. Gaps to handle: (i) almost no non-toxic posts → take normal comments from Civil Comments for E2/ORIG; (ii) identity information → use the Civil Comments identity annotations (Borkan et al., 2019) where the comment IDs can be linked [VERIFY linkability and licence before committing]; (iii) a different platform and annotation scheme, which is the point of the replication. Pre-register sample size (e.g. 200 toxic + 200 normal posts, seed 42) and the same hypotheses before any model call.

**P3 — Comparable baselines (post-level split, no leakage of metamorphic variants).**
1. Lexical: keep word-LR/char-LR.
2. Fine-tuned encoder (e.g. a base-size transformer) on HateXplain train posts only.
3. **Policy-conditioned** baseline: input = [policy text; post]. Cheapest option: a zero-shot NLI model with the policy as hypothesis; stronger option: fine-tune the encoder on (policy, post, label) with the original and the narrowed (R2) policy so it can react to policy changes. Evaluate on ORIG, E1, E1-CF, R1–R3.

**P4 — Oracle validation still missing.** R2 hate-speech and normal strata (stratified 50 + 50); I2 neutrality (20% sample); I3 regenerated with a non-evaluated model (e.g. one of the extra models in `run_extra_models.sh`), screened by a second non-evaluated model and a human check of 20%; report the 98 missing paraphrases by label.

**P5 — Release.** English README section (install, Ollama setup, commands per table/figure), dataset manifest with full hashes (HateXplain commit 01d7422; `Data/dataset.json` SHA-1 d090baf2699c5ad488ccea7fd620db7fe1634d6b, verified 18 Nov 2026), frozen release + Zenodo DOI at submission.

**Manuscript after P1:** replace E1-CF limitation 2 and the Discussion "What they do not establish" paragraph with the H1–H3 results; keep NEU as identity neutralisation; decide the title only after the decision rule in §6 is applied.
