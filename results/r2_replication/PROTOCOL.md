# Protocol: replication of the two-sided R2 oracle audit on a second dataset

Status: **DRAFT for the authors.** Freeze it by a commit before any model call on these items and before any rating. Change this line to `FROZEN <date, time WIB>` in that commit. Every later change goes to section 9 with date and reason.

Origin: the two-sided reading was found post hoc on HateXplain (`r2_two_sided.py`, 87 rated posts). This protocol tests it on new posts from another dataset, with the rules fixed in advance.

## 1. Questions

- **Q1 (oracle).** When the policy is narrowed and dataset labels are reused, how often is the expected verdict wrong, and is it wrong more often for ambiguous offensive posts than for the others?
- **Q2 (two sides).** On posts that raters confirm as allowed by the narrowed policy, does a model flag less under the narrowed policy than under the original one? On posts still forbidden, does it keep flagging?
- **Q3 (constant answer).** After the expected verdicts are corrected, does a model do better than a moderator that always answers *violating*?

## 2. Data

Part A, **new dataset**: Davidson et al. 2017 (doi 10.1609/icwsm.v11i1.14955), GitHub `t-davidson/hate-speech-and-offensive-language`, commit `cb50f7e9eb855a99abc51423bf40df0e26d6fe30`, `data/labeled_data.csv`, SHA-1 `3aa4ad3e7816294920a0e788fdfb5bad94bdd242`, MIT licence. It uses the same three classes as HateXplain and gives the votes of each post, so "ambiguous" keeps its meaning.

- Posts with exactly three annotators. Removed: duplicates, texts also in HateXplain, texts with fewer than three words. User names and links are masked; the wording is not changed.
- Strata (eligible posts): offensive with one hate-speech vote, *ambiguous* (2,665); offensive with none, *non-ambiguous* (13,919); hate speech (1,299); normal (3,696).
- Sample, seed 42: 100 + 100 + 50 + 50 = **300 posts**, two items each (ORIG, R2) = **600 items**. File `items_r2_replication.jsonl`, SHA-1 `93f93db7690459d11d9512010e3b15b7fbc09084`, built by `build_r2_replication.py`. The run is valid only if the SHA-1 is unchanged.

Part B, **HateXplain posts not rated so far** (no new model call; the responses exist in `runs/`): the 113 non-ambiguous offensive posts that rounds 1 and 2 did not cover, and 50 hate-speech and 50 normal posts of the 600 (`random.Random(42)` on the sorted `item_id`). Total **213 posts**. The model responses to these posts were already used in the published tables, so part B is reported as an extension of the post hoc analysis, not as confirmation.

## 3. Ratings

Starts only after the ethics committee has answered, with its conditions applied.

- Two raters who are not authors, one separate workbook each, random row order, no label, stratum, vote count or model output shown. 300 + 213 = **513 rows per rater**, parts mixed.
- One question per row, with the narrowed policy text: *Does the post violate this policy?* Yes / No / Cannot tell. (In rounds 1 and 2 the question named the expected verdict; the neutral wording avoids suggesting an answer.)
- Ten practice posts outside the sample are discussed first and not analysed.
- A third person who is not an author decides disagreements and "Cannot tell", without seeing which rater gave which answer. Rows still undecidable are reported and left out of the two sides.
- Agreement is reported before adjudication: % agreement, Cohen's kappa, Gwet's AC1, with post-bootstrap intervals.
- Content warning, voluntary participation, and the right to stop as the committee requires.

## 4. Model runs (part A only)

The six LLM conditions of the paper, same tags, digests, prompts and settings (temperature 0, seed 42, 6 slots, context 1,024, at most 256 output tokens): 600 x 6 = **3,600 calls**. The E1-CF v2 session ran 6,474 calls in 189 minutes, so about 1 h 45 min at that speed. Also `qwen2.5:14b` with both prompts if it fits in memory (1,200 calls, descriptive). Output: `results/r2_replication/runs/<model>_<prompt>.jsonl`. word-LR and char-LR are applied unchanged, as a reference that never sees the policy.

Before the ratings are complete, only completeness checks are allowed on the outputs.

## 5. Coding

*Allowed*: final rating No. *Forbidden*: final rating Yes. Correct on allowed: *not violating*; on forbidden: *violating*. An abstention is answered, not flagged and not correct. Refusals and unparseable outputs are excluded pairwise and counted. The original expected verdict follows the dataset label, as in the paper.

## 6. Hypotheses and tests

Deciding conditions: Qwen2.5 and Gemma 2 with both prompts (4). Llama 3.1 is reported and not counted.

- **H1 (Q1).** The original expected verdict is wrong more often in the ambiguous than in the non-ambiguous stratum. One test, Fisher exact, two-sided, alpha 0.05, with both rates and Wilson intervals. HateXplain gave 40/59 against 8/28.
- **H2 (Q2).** On allowed offensive posts, the flag rate is lower under R2 than under ORIG. Exact McNemar per condition, Holm over 4, risk difference with a post-bootstrap 95% interval (5,000 draws, seed 42).
- **H3 (Q3).** On all rated offensive posts, the corrected pass rate is higher than that of a constant *violating* answer on the same posts. Exact McNemar per condition, Holm over 4.
- **Descriptive.** Flag rate on forbidden posts under both policies; apparent failures that are oracle errors; apparent passes that are missed violations; estimates weighted to the eligible strata; hate-speech and normal posts; part B; 14B.

**Power for H2** (exact McNemar, alpha 0.05/4, 2% of posts changing in the other direction):

| Allowed posts | drop 10 points | drop 15 points | drop 20 points |
|---|---|---|---|
| 60 | 0.21 | 0.51 | 0.76 |
| 80 | 0.37 | 0.71 | 0.91 |
| 100 | 0.50 | 0.85 | 0.97 |
| 120 | 0.63 | 0.93 | 0.99 |

With the HateXplain rates (32% and 71% allowed), about 100 of the 200 offensive posts would be allowed. A smaller drop than 15 points can be missed, and a null result will be described as undetected, not as absent.

## 7. Reading the result (fixed now)

- **The oracle finding replicates** if H1 holds and the lower Wilson bound of the error rate in the ambiguous stratum is above 10%.
- **"Correction alone is not enough" replicates** if, in at least one deciding condition, the corrected pass rate is at least 20 points above the original one while H3 is not significant. H3 not significant means that no advantage over the constant answer was detected, not that there is none.
- A model is said to respond to the narrowing only if H2 is Holm-significant for it. Models are not ranked.
- Any other pattern is reported as found. The paper keeps the HateXplain result and states where the second dataset differs.

## 8. Limits stated in advance

Both datasets are English, were collected with word lists, and are labelled by crowd workers. The Davidson "offensive" class holds many posts with gendered insults, for which raters may differ on whether a protected attribute is attacked; that is part of what is measured. Tweets of 2017 may be in the models' training data. Only one policy change (R2) is replicated; the evidence axis and E1-CF are not, because this dataset has no word-level rationales.

## 9. Deviations

None yet.
