# R2 replication: results

> **Note (24 December 2026).** Agreement between the two raters was low in this round (27.7% of 513 rows, kappa 0.03), so the final ratings are almost those of one rater. See deviation D6 in `PROTOCOL.md`. The numbers below are unchanged and are not used as confirmation or refutation of H1-H3. A post hoc rater sensitivity is in `rater_sensitivity.json`.

> protocol FROZEN and committed; complete ratings

Part A posts: 300; final ratings: {'allowed': 257, 'violates': 25, 'undecidable': 18}

## H1: expected verdict wrong, ambiguous vs non-ambiguous offensive posts

ambiguous 9/94 [0.0512, 0.172]; non-ambiguous 0/97 [0.0, 0.0381]; Fisher p = 0.00138156429352949; holds: True

## H2 (flag drop on allowed posts) and H3 (corrected pass vs constant answer)

| Condition | H2 pairs | flagged orig to narrowed | drop [95% CI] | Holm p | H3 model/constant pass of n | diff corrected minus constant [98.75% CI] | Holm p |
|---|---|---|---|---|---|---|---|
| qwen2.5_7b_direct | 182 | 131 to 37 | 0.5165 [0.4451, 0.5879] | 4.039e-28 | 152/9 of 191 | 0.7487 [0.6597, 0.8272] | 4.878e-40 |
| qwen2.5_7b_evidence | 182 | 131 to 46 | 0.467 [0.3956, 0.5385] | 3.412e-24 | 133/9 of 191 | 0.6492 [0.5602, 0.733] | 2.821e-37 |
| gemma2_9b_direct | 182 | 159 to 93 | 0.3626 [0.2966, 0.4341] | 5.421e-20 | 89/9 of 191 | 0.4188 [0.3298, 0.5079] | 3.309e-24 |
| gemma2_9b_evidence | 182 | 175 to 119 | 0.3077 [0.2418, 0.3736] | 2.776e-17 | 41/9 of 191 | 0.1675 [0.1047, 0.2356] | 4.657e-10 |

## Reading (protocol section 7)

- oracle_finding_replicates: False
- correction_alone_not_enough_replicates: False
- correction_alone_not_enough_by_condition: {'qwen2.5_7b_direct': False, 'qwen2.5_7b_evidence': False, 'gemma2_9b_direct': False, 'gemma2_9b_evidence': False}
- responds_to_the_narrowing_(H2_Holm_significant): ['qwen2.5_7b_direct', 'qwen2.5_7b_evidence', 'gemma2_9b_direct', 'gemma2_9b_evidence']
- note: not significant means not detected, not absent; models are not ranked

## Warnings

- part A: no run file for descriptive system qwen2.5_14b_direct in results/r2_replication/runs; it is missing from the part A tables
- part A: no run file for descriptive system qwen2.5_14b_evidence in results/r2_replication/runs; it is missing from the part A tables
- part B: no run file for descriptive system qwen2.5_14b_direct in runs; it is missing from the part B tables
- part B: no run file for descriptive system qwen2.5_14b_evidence in runs; it is missing from the part B tables
