# R2 replication, round 2: results

> Round 2 status: **PRIMARY analysis**. Criterion: Cohen's kappa >= 0.6 or Gwet's AC1 >= 0.6 on the 230 rows before adjudication; kappa 0.8243, AC1 0.9446, met: True.
> Round 1 is in `RESULTS.md` and is always reported next to this round, whatever direction it points.
> Answers to *did you take part in round 1*: rater 1 = Ya, rater 2 = Ya, adjudicator = Ya (deviation D7 of `PROTOCOL_ROUND2.md`: "Ya" was allowed and recorded).

> protocol FROZEN and committed; complete ratings

Part A posts: 200; final ratings: {'allowed': 183, 'violates': 15, 'undecidable': 2}

## H1: expected verdict wrong, ambiguous vs non-ambiguous offensive posts

ambiguous 14/99 [0.0861, 0.2235]; non-ambiguous 1/99 [0.0018, 0.055]; Fisher p = 0.0006357660228848899; holds: True

## H2 (flag drop on allowed posts) and H3 (corrected pass vs constant answer)

| Condition | H2 pairs | flagged orig to narrowed | drop [95% CI] | Holm p | H3 model/constant pass of n | diff corrected minus constant [98.75% CI] | Holm p |
|---|---|---|---|---|---|---|---|
| qwen2.5_7b_direct | 183 | 132 to 36 | 0.5246 [0.4536, 0.5956] | 1.01e-28 | 160/15 of 198 | 0.7323 [0.6515, 0.8131] | 1.253e-40 |
| qwen2.5_7b_evidence | 183 | 132 to 46 | 0.4699 [0.3934, 0.541] | 1.725e-24 | 140/15 of 198 | 0.6313 [0.5455, 0.7172] | 1.411e-37 |
| gemma2_9b_direct | 183 | 160 to 93 | 0.3661 [0.2951, 0.4372] | 2.711e-20 | 95/15 of 198 | 0.404 [0.3182, 0.4899] | 3.309e-24 |
| gemma2_9b_evidence | 183 | 175 to 120 | 0.3005 [0.2348, 0.3663] | 8.049e-16 | 47/15 of 198 | 0.1616 [0.101, 0.2323] | 4.657e-10 |

## Reading (protocol section 7)

- oracle_finding_replicates: False
- correction_alone_not_enough_replicates: False
- correction_alone_not_enough_by_condition: {'qwen2.5_7b_direct': False, 'qwen2.5_7b_evidence': False, 'gemma2_9b_direct': False, 'gemma2_9b_evidence': False}
- responds_to_the_narrowing_(H2_Holm_significant): ['qwen2.5_7b_direct', 'qwen2.5_7b_evidence', 'gemma2_9b_direct', 'gemma2_9b_evidence']
- note: not significant means not detected, not absent; models are not ranked

## Warnings

- part A: no run file for descriptive system qwen2.5_14b_direct in results/r2_replication/runs; it is missing from the part A tables
- part A: no run file for descriptive system qwen2.5_14b_evidence in results/r2_replication/runs; it is missing from the part A tables

## Round 1 and round 2 side by side

| | Round 1 | Round 2 |
|---|---|---|
| rater agreement before adjudication | 0.2768 (kappa 0.0276, AC1 0.0169), n = 513 | 0.9522 (kappa 0.8243, AC1 0.9446), n = 230 |
| final ratings, offensive and other part A posts | {'allowed': 257, 'violates': 25, 'undecidable': 18} | {'allowed': 183, 'violates': 15, 'undecidable': 2} |
| H1 wrong verdict, ambiguous vs non-ambiguous | 9/94 vs 0/97, Fisher p = 0.001382, holds: True | 14/99 vs 1/99, Fisher p = 0.0006358, holds: True |
| qwen2.5_7b_direct: H2 drop [95% CI] / H3 corrected minus constant [98.75% CI] | 0.5165 [0.4451, 0.5879] / 0.7487 [0.6597, 0.8272] | 0.5246 [0.4536, 0.5956] / 0.7323 [0.6515, 0.8131] |
| qwen2.5_7b_evidence: H2 drop [95% CI] / H3 corrected minus constant [98.75% CI] | 0.467 [0.3956, 0.5385] / 0.6492 [0.5602, 0.733] | 0.4699 [0.3934, 0.541] / 0.6313 [0.5455, 0.7172] |
| gemma2_9b_direct: H2 drop [95% CI] / H3 corrected minus constant [98.75% CI] | 0.3626 [0.2966, 0.4341] / 0.4188 [0.3298, 0.5079] | 0.3661 [0.2951, 0.4372] / 0.404 [0.3182, 0.4899] |
| gemma2_9b_evidence: H2 drop [95% CI] / H3 corrected minus constant [98.75% CI] | 0.3077 [0.2418, 0.3736] / 0.1675 [0.1047, 0.2356] | 0.3005 [0.2348, 0.3663] / 0.1616 [0.101, 0.2323] |
| oracle finding replicates (section 7) | False | False |
| correction alone not enough replicates (section 7) | False | False |
