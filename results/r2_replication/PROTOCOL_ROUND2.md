# Protocol, round 2: new raters for the R2 replication

Status: **FROZEN 24 December 2026, 18:07 WIB; code commit 4687038.** No round-2 calibration and no round-2 rating exists, and no workbook has been made. Every later change goes to section 9 with date and reason.

## 1. Why a second round, said plainly

Round 1 (`PROTOCOL.md`, results in `RESULTS.md`) was rated by two raters who agreed on 142 of 513 rows (27.7%; Cohen's kappa 0.03; Gwet's AC1 0.02), against 87.4% (kappa 0.75) on R2 in the HateXplain rounds 1 and 2. The adjudicator decided 372 rows and gave the same answer as rater 2 on 369 of them, so the final ratings of round 1 are almost those of one rater (deviation D6). A post hoc sensitivity (`rater_sensitivity.json`) shows that the hypothesis tests point in different directions depending on which rater is used.

**The round-1 results have been seen.** Round 2 is therefore not a pre-registered test of an unseen outcome. It is a second rating of the same posts by other people, written down before any new rating exists. **The results of both rounds are reported, whichever direction they point**, and round 1 is not removed, replaced or edited.

## 2. Rows and tests

- **230 rows per rater**: the 200 offensive posts of part A (100 ambiguous, 100 non-ambiguous) and the 30 bridge posts of `rating_frame.jsonl`. No new draw: the rows are those item_ids of the round-1 frame. File `round2/rating_frame_round2.jsonl`, SHA-1 `89ebe443445bce0683dbb5b08edd00be639995b0`. The 400 item lines (ORIG and R2) of the 200 offensive posts are in `round2/items_r2_round2_offensive.jsonl`, copied unchanged from `items_r2_replication.jsonl`, SHA-1 `fc62dcea6806403c48365753641fccf2e47f2623`. Both files are built by `build_r2_round2_inputs.py`.
- The 50 hate-speech and 50 normal posts of part A and part B are not rated again; they stay descriptive in round 1.
- **Tests, rules and model responses are exactly those of `PROTOCOL.md`** sections 5 to 7: H1 (Fisher), H2 (exact McNemar, Holm over four conditions), H3 (corrected pass versus the constant answer, 98.75% interval), the section 7 reading rules, the coding of abstentions, refusals and unparseable outputs, and the same four deciding conditions. The model responses are those already in `runs/`; **no new model call**. The analysis runs the unchanged `analyse()` of `analyze_r2_replication.py` through `analyze_r2_round2.py`.

## 3. People

- Two **new raters** and one **new adjudicator**: three different people, none an author, none of whom took part in round 1 (as rater, adjudicator or calibration). The instruction sheet asks each person whether they took part in round 1, and the export refuses any "Ya".
- Adults who read informal English without help. The safeguards of `PROTOCOL.md` section 3 apply as the authors apply them (see D1 there): voluntary participation, content warning, written agreement in the workbook, the right to skip rows, pause or stop without consequence. **No ethics-committee review was requested and no approval or exemption is claimed.**
- Raters and adjudicator do not receive the repository link.

## 4. Calibration before the rating

- **Calibration 1**: 30 Davidson posts outside the 300-post sample and outside the 10 practice posts, 10 ambiguous offensive, 10 non-ambiguous offensive, 10 hate speech; `random.Random(44)` per stratum on the sorted ids of the eligible posts. File `round2/calibration1_items.jsonl`, SHA-1 `2add5da0bb0ea3431edc4a07c820638ccfb05e45`.
- The two raters rate the 30 rows **separately** (own workbook, own random order). Then the rows on which they differ are discussed together (`calibration<N>_differences.csv`).
- **To continue** to the main rating: agreement of at least **80%** and Gwet's AC1 of at least **0.60**, over the three answers, on the 30 rows before the discussion. `build_r2_round2_sheets.py calibration-check` computes both and writes `round2/calibration_attempt<N>.json` (no rater identity).
- If calibration 1 fails: **one more calibration** with 30 other posts outside the sample, the practice posts and calibration 1 (same strata; `random.Random(45)` per stratum). File `round2/calibration2_items.jsonl`, SHA-1 `ddd485ce23b70de95d5385a87de20149e8bc5cbd`. Same rule.
- If calibration 2 fails too: **stop and report.** There is no third attempt; the tool refuses it.
- Calibration rows are never analysed. The discussion may align the raters' reading of the policy; that is its purpose, and it is reported.
- The main workbooks are not made until one attempt has passed.

## 5. Instructions

Indonesian, as in round 1: four steps, the one-question decision rule, the narrowed policy in Indonesian (`hitl_sheet.NARROW`) and in the English original given to the models, the question *Menurut kebijakan sempit ini, apakah postingan ini melanggar?*, the three answers *Melanggar*, *Tidak melanggar*, *Tidak bisa menilai*, the rights, and the rules (no AI, no discussion with other raters except in the calibration discussion). New in round 2: **three examples written by the authors, not taken from any dataset**: a rude remark without a protected attribute (answer *Tidak melanggar*); an attack on a group because of a protected attribute (answer *Melanggar*); a mention of a group without an attack (answer *Tidak melanggar*). Raters and adjudicator see the same examples.

## 6. Adjudicator

- Decides every row on which the raters differ or at least one answered "Cannot tell", including rows where both did; a row the adjudicator cannot decide is *undecidable*, counted and left out of the tests (`PROTOCOL.md` section 3).
- Receives a workbook **only from `build_r2_round2_sheets.py adjudicate`**, made after the two completed rater workbooks are **locked**: `lock` writes their SHA-1 into `round2/locked_workbooks.json`, and `adjudicate` and `export` refuse if a rater workbook changed after the lock. The adjudicator receives no rater workbook, sees both answers without rater names, in a random order per row.

## 7. Reporting

- **Both rounds are reported**, side by side in `RESULTS_ROUND2.md`, with agreement before adjudication, final rating counts, H1, H2, H3 and the section 7 readings for each.
- **Round 2 is the primary analysis only if the agreement of the two round-2 raters before adjudication, on the 230 rows, is at least 0.60 as Cohen's kappa or as Gwet's AC1.** Otherwise round 2 is reported next to round 1 and **neither round is the primary analysis**.
- A result is described as the data show it. Not significant means not detected, not absent. Models are not ranked. The deviations D1 to D6 and the post hoc sensitivity stay in the report.

## 8. Files and tools

- `build_r2_round2_inputs.py` (frame, offensive items, calibration posts; needs the Davidson CSV, SHA-1 verified), `build_r2_round2_sheets.py` (calibration-build, calibration-check, build, lock, adjudicate, export), `analyze_r2_round2.py`, tests `tests/test_build_r2_round2_sheets.py`, `tests/test_r2_round2_inputs.py` (synthetic data only).
- Workbooks in `materials/round2/`, key and a **new secret seed** in `private/round2/` (both git-ignored; never committed, never opened). The secret is different from the round-1 secret.
- Records without rater identity in `round2/`: `calibration_attempt<N>.json`, `locked_workbooks.json`, `ratings_final_round2.csv`, `ratings_final_round2_participation.json`, `analysis_round2.json`, `RESULTS_ROUND2.md`.

## 9. Deviations

**D7 (24 December 2026): people who took part in round 1 are no longer excluded; their answer is recorded.** Section 3 required that the raters and the adjudicator had not taken part in round 1 and that the tools refuse any "Ya" to the question *did you take part in round 1*. The first two calibration workbooks came back with "Ya" from both raters (the tool refused them). The authors have only these two people available, and decided to drop the exclusion. **The decision was made before any calibration agreement was computed**: calibration-check had not been run on these files and no agreement figure, for any rater pair, had been seen. What changed: `build_r2_round2_sheets.py` no longer refuses "Ya" (calibration, rater and adjudicator); it still refuses a blank answer; `calibration_attempt*.json` and `ratings_final_round2_participation.json` store the answers as given instead of a fixed "Tidak"; `RESULTS_ROUND2.md` prints them. The calibration thresholds (agreement at least 80% and Gwet's AC1 at least 0.60 before discussion), the 230 rows, the adjudication rule and the reporting rules of sections 4 to 7 are unchanged. **Consequence for the reading:** if a rater also rated the same items in round 1, the round-2 ratings are not independent of round 1 (memory, anchoring), and agreement between the two rounds cannot be read as an independent replication. Whether these two people took part in round 1 is as they answered in the workbook, not checked by the authors. Round 2 is then at most a repeat rating by the same or overlapping people, and is reported as such.

- **D8, 25 December 2026 (before the round-2 adjudication sheet exists).** The correction of D6 in `PROTOCOL.md` also applies to section 1 here. The round-2 raters are the same two people as in round 1, so round 2 is a repeat rating after calibration, not a rating by new people; the title and section 1 are to be read that way.
- **D9, 25 December 2026 (before the round-2 adjudication sheet exists).** Adjudicator of round 2: the first author, because no other person is available. This departs from section 3. He knows the round-1 results, decides alone, and does not discuss any row with the raters or anyone else before all rows are decided. The following is fixed now and reported next to the main result: the same analysis on the rows on which the two raters agreed before adjudication, with rater 1 only, and with rater 2 only; and the number of rows on which the adjudicator chose the answer of rater 1, of rater 2, or neither.
- **D10, 25 December 2026 (after the results were seen).** The bridge comparison read the first rating of the wrong relation for posts that have several rated relations. The lookup now uses R2 only. Bridge agreement changes from 61.5% to 88.5% (round 1) and from 46.4% to 82.1% (round 2). The bridge is descriptive; H1-H3 and the section 7 readings do not change.
