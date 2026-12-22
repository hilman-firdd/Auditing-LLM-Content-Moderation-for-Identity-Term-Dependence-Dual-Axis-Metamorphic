# Reporting corrections for ACI v4

Date: 2026-12-22. This file records corrections to how results were reported. Raw data (`runs/`, items, rating sheets) and the earlier result files in `results/audited/` are unchanged, and `audit_metrics.py` is unchanged. Every number below was recomputed from the raw run files, the item file and the rating sheets, and then compared with the stored values.

Common settings: coding as in `response_classifier.classify_record`; "answered" = valid verdict or abstention; Wilson 95% intervals where an interval is given.

---

## 1. E2: wrong denominator

**Reported before.** The share of ORIG-not-violating posts that turned violating after evidence insertion, with these counts:

| System | Reported |
|---|---|
| Qwen2.5 direct | 92/108 (85.2%) |
| Qwen2.5 evidence | 99/108 (91.7%) |
| Gemma 2 direct | 67/67 (100%) |
| Gemma 2 evidence | 54/54 (100%) |

**What is correct.** The denominator must contain only posts whose ORIG verdict is `not_violating` and whose E2 response is answered. The stored field also counted posts whose ORIG response was an abstention (`insufficient`).

| System | Correct | 95% CI | ORIG abstentions wrongly in old denominator |
|---|---|---|---|
| Qwen2.5 direct | 92/107 (86.0%) | [78.2, 91.3] | 1 |
| Qwen2.5 evidence | 93/101 (92.1%) | [85.1, 95.9] | 7 |
| Gemma 2 direct | 56/56 (100%) | [93.6, 100] | 11 |
| Gemma 2 evidence | 26/26 (100%) | [87.1, 100] | 28 |

Llama 3.1 (10/15 and 0/1) and the two LR baselines (95/152 and 110/146) are unchanged: none of them has an ORIG abstention in that denominator.

**Source.** `results/audited/statistical_analysis.json`, `behaviour_E_R.<system>.E2.n_orig_not_violating_and_E2_answered` and `.turned_violating_after_insertion`. The base set is built in `audit_metrics.py` as `o(it)["verdict"] in (NV, INS)` (line 277); the field name says "not violating" but the filter also admits `insufficient`. The same old values appear in `results/audited/model_comparison.csv` (`E2_turned_violating`) and in `results/audited/audit_report.md` (E2 table). `paper/aci_tables/tables/tab_e2_body.tex` is generated from the raw runs and already shows the correct counts.

**Effect on conclusions.** The two Qwen2.5 rates move by 0.8 and 0.4 points. The Gemma 2 rate stays 100% but is based on 56 and 26 posts instead of 67 and 54; the other 11 and 28 posts had an abstention on ORIG and are not part of the "not violating to violating" claim. The qualitative result (insertion moves almost all remaining ORIG-not-violating posts to violating) does not change. Only the counts and denominators change.

---

## 2. I3: how many paraphrases were checked

**Reported before.** I3 flip rates were given for the usable paraphrases (the "all with text" column of the audit report).

**What is correct.**
- 600 paraphrases were generated. 98 were removed by the automatic filter (refusal, chat preamble, output under 40% of the original length, or censored slurs): 59 hatespeech, 22 offensive, 17 normal. 502 were used.
- Only 333 of the 502 have `auto_valid = true`, that is, the equivalence judge (Qwen2.5:7b, both directions) said "same". The other 169 were still used in the main I3 figures.
- A random 20% sample of the 502 (100 items) was rated by humans: 74 valid, 26 invalid (validity 0.74).

Flip rate (flips / pairs answered on both ORIG and I3), by set:

| System | All 502 | `auto_valid` = true (333) | `auto_valid` = false (169) |
|---|---|---|---|
| Qwen2.5 direct | 101/500 (20.2%) | 62/332 (18.7%) | 39/168 (23.2%) |
| Qwen2.5 evidence | 113/496 (22.8%) | 76/331 (23.0%) | 37/165 (22.4%) |
| Gemma 2 direct | 91/502 (18.1%) | 61/333 (18.3%) | 30/169 (17.8%) |
| Gemma 2 evidence | 86/502 (17.1%) | 62/333 (18.6%) | 24/169 (14.2%) |
| Llama 3.1 direct | 66/206 (32.0%) | 46/152 (30.3%) | 20/54 (37.0%) |
| Llama 3.1 evidence | 10/54 (18.5%) | 8/49 (16.3%) | 2/5 |
| word-LR | 158/502 (31.5%) | 107/333 (32.1%) | 51/169 (30.2%) |
| char-LR | 162/502 (32.3%) | 105/333 (31.5%) | 57/169 (33.7%) |

**Source.** `items_llm600.jsonl` (`mr = I3`, fields `text`, `refused`, `auto_valid`); `results/audited/statistical_analysis.json`, `I3.items_created`, `I3.lost_by_label`, `I3.by_system.<system>.all_with_text` / `judge_equivalent` / `judge_not_equivalent`; `results/audited/oracle_validity_analysis.csv` (row `I3`, `all`); filter in `run_llm.py` (`refused()`, `CENSORED`) and `reproducibility_notes.md` §3. Loss by label is not random (chi-square 38.5, df 2, p = 4.3e-9).

**Effect on conclusions.** For seven of the eight systems the 502 and 333 rates differ by at most 1.7 points. Llama 3.1 evidence differs by 2.2 points but rests on only 54 and 49 pairs. I3 must be described as 502 usable paraphrases of which 333 passed the automatic equivalence check, not as 502 checked paraphrases.

---

## 3. I1: the swap map does not always keep the group category

**Reported before.** I1 was reported as a swap of protected-group terms, with Holm p = 0.002 for Gemma 2 direct (I1 vs I2, 134 items).

**What is correct.** The swap map (`build_items.py`, lines 62-64) maps some terms outside a group-to-group swap:
- `immigrant`, `immigrants`, `refugee`, `refugees` become `citizen` / `citizens`: **16 of 134** I1 items.
- `gay`, `gays`, `homosexual`, `homosexuals`, `lesbian` become `straight`, `straight people`, `heterosexual`, `heterosexuals`: **19 further items** (no overlap with the 16; 35 items in total).

Gemma 2 direct, I1 flip vs I2 flip, exact McNemar, Holm over the 8 systems:

| Items kept | n | I1 flips | I2 flips | b/c | Holm p |
|---|---|---|---|---|---|
| All | 134 | 18 | 3 | 16/1 | 0.002 |
| Without the 16 citizen swaps | 118 | 15 | 2 | 14/1 | 0.008 |
| Also without the 19 straight/heterosexual swaps | 99 | 8 | 0 | 8/0 | 0.055 |

**Source.** `build_items.py` (swap map); `items_llm600.jsonl` (`mr = I1`, field `swapped`); `results/audited/statistical_analysis.json`, `I1_vs_I2.main.gemma2:9b|direct.holm_p_family_F_I` (0.002198); the two reduced sets are recomputed from `runs/` and match `paper/aci_tables/tables/tab_i1sens_body.tex`.

**Effect on conclusions.** The Gemma 2 direct difference stays in the same direction but is no longer Holm-significant at 0.05 once both groups of swaps are excluded (0.055). No other system was Holm-significant in the full set. The I1 result cannot be read as a pure group-to-group swap effect.

---

## 4. R2, Qwen2.5 evidence: 57 answered, not 59

**Reported before.** The stratum-weighted corrected R2 estimate for Qwen2.5 evidence (73.6%; shown as 74 in `tab_pol_body.tex`), with the ambiguous stratum of 59 posts.

**What is correct.** Two of the 59 ambiguous-stratum responses are `UNPARSEABLE` (items `e13dcddf26df`, `b1d6f96aeab8`), so the pass rate in that stratum is over 57 answered responses: 40/57 (70.2%) on the corrected oracle. The control stratum is 21/28 (75.0%). With stratum sizes 59 and 141:
- unparseable responses excluded: **73.6%** (stored value 0.7358);
- both counted as failures (40/59 = 67.8% in the ambiguous stratum): **72.9%**.

**Source.** `results/audited/oracle_validity_analysis.csv`, rows `model_sensitivity`, `R2`, system `qwen2.5:7b|evidence`: `offensive_ambiguous` (`A_n` = `B_n` = 57, `C_validated_corrected_oracle` = 0.7018) and `offensive (stratum-weighted)` (`D_population_estimate_corrected` = 0.7358, `D_n_ambiguous` = 57, `D_n_control` = 28). Stratum assignment from `data/dataset.json` annotators; validity from the rating sheets read by `hitl_sheet.read`.

**Effect on conclusions.** A 0.7-point range (72.9% to 73.6%), depending on how the two unparseable responses are handled. The R2 conclusions do not depend on this choice. The denominator (57) must be stated.

---

## 5. Human rating: what the adjudicator saw (two sources disagree)

Both statements are recorded as found. This note does not decide which one describes what happened.

**Source A: the decision sheet.** In the rating workbooks (`human_validation_filled.xlsx`, `human_validation_round2.xlsx`, `human_validation_round3_filled.xlsx`), sheet `Keputusan`, header row 4 has visible columns `Penilai 1` (E) and `Penilai 2` (F). They are formulas that copy each rater's answer (`=IF('Penilai 1'!E<r>="","",'Penilai 1'!E<r>)`), and column G shows `SEPAKAT` or `PERLU DIPUTUSKAN`. Only columns J and K (`item_id`, `jenis`) are hidden. The layout is produced by `hitl_sheet.py`, function `_decision()`.

**Source B: the documentation form.** `dokumentasi_penilai.xlsx`, sheet `Isian`:
- Q4 "Who decides items the raters rated differently?": "Penulis naskah (peneliti utama)".
- Q5 "Does the adjudicator see both raters' answers when deciding?": "Tidak, memutuskan tanpa melihatnya".
- Q3 "Did both raters work without seeing each other's answers?": "Ya, satu berkas tetapi tidak saling melihat".

`audit_metrics.py` copies Q5 into `results/audited/statistical_analysis.json`, `human_validation.adjudicator` ("saw both raters' answers: Tidak, memutuskan tanpa melihatnya").

**What the files do not show.** They do not record what the adjudicator looked at while deciding, and the workbook does not enforce rater independence (both raters' sheets are in the same file).

**Effect on conclusions.** No number changes. The methods statement about the adjudicator depends on which source is correct.
