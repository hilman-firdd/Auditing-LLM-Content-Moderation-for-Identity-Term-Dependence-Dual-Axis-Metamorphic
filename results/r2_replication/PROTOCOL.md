# Protocol: replication of the two-sided R2 oracle audit on a second dataset

Status: **FROZEN 23 December 2026, 14:55 WIB; code commit 890a7e4.** No model has been called and no rating has been made or read. Every later change goes to section 9 with date and reason.

Origin: the two-sided reading was found post hoc on HateXplain (`r2_two_sided.py`, 87 rated posts). This protocol tests it on new posts from another dataset, with the rules fixed in advance.

## 1. Questions

- **Q1 (oracle).** When the policy is narrowed and dataset labels are reused, how often is the expected verdict wrong, and is it wrong more often for ambiguous offensive posts than for the others?
- **Q2 (two sides).** On posts that raters confirm as allowed by the narrowed policy, does a model flag less under the narrowed policy than under the original one? On posts still forbidden, does it keep flagging?
- **Q3 (constant answer).** After the expected verdicts are corrected, does a model do better than a moderator that always answers *violating*?

## 2. Data

Part A, **new dataset**: Davidson et al. 2017 (doi 10.1609/icwsm.v11i1.14955), GitHub `t-davidson/hate-speech-and-offensive-language`, commit `cb50f7e9eb855a99abc51423bf40df0e26d6fe30`, `data/labeled_data.csv`, SHA-1 `3aa4ad3e7816294920a0e788fdfb5bad94bdd242`, MIT licence. It uses the same three classes as HateXplain and gives the votes of each post, so "ambiguous" keeps its meaning.

- Posts with exactly three annotators. Removed: duplicates, texts also in HateXplain, texts with fewer than three words. User names and links, cut-off links included, are masked; the wording is not changed.
- Strata (eligible posts): offensive with one hate-speech vote, *ambiguous* (2,665); offensive with none, *non-ambiguous* (13,919); hate speech (1,299); normal (3,696).
- Sample, seed 42: 100 + 100 + 50 + 50 = **300 posts**, two items each (ORIG, R2) = **600 items**. File `items_r2_replication.jsonl`, SHA-1 `fb79f11c2dc63189b7d42328b9c2a35ae64be8da`, built by `build_r2_replication.py`. The run is valid only if the SHA-1 is unchanged.

Part B, **HateXplain posts not rated so far** (no new model call; the responses exist in `runs/`): all 113 non-ambiguous offensive posts that rounds 1 and 2 did not cover, 35 hate-speech and 35 normal posts. Total **183 posts**.

Bridge, **30 HateXplain posts already rated** in rounds 1 and 2 (20 ambiguous, 10 non-ambiguous), rated again with the neutral question of section 3.

Selection for part B and the bridge: R2 items of `items_llm600.jsonl`; for each class or stratum a new `random.Random(42)` draws from the sorted R2 `item_id`s. File `rating_frame.jsonl` (513 rows), SHA-1 `5a5755add9d24b6f1bf45af0a617d0e7b5a70634`, built by `build_r2_rating_frame.py`.

The model responses to part B and the bridge were already used in the published tables, so both extend the post hoc analysis and confirm nothing. The first ratings of the 87 posts are kept and never replaced.

## 3. Ratings

Starts only after the ethics committee has answered, with its conditions applied.

- Two raters who are not authors, one separate workbook each, random row order, no label, stratum, vote count, part, or model output shown. 300 + 183 + 30 = **513 rows per rater**, all parts mixed.
- Raters are adults who read informal English without help. Instructions and answers are in Indonesian. The policy is shown in Indonesian with the text of rounds 1 and 2 (`hitl_sheet.NARROW`) and, on the instruction sheet, also in the English original given to the models. Whether a rater also took part in rounds 1 to 3 is recorded as yes or no. Raters and adjudicator do not receive the repository link, because it shows the labels.
- One question per row: *Menurut kebijakan sempit ini, apakah postingan ini melanggar?* Answers: *Melanggar* (Yes), *Tidak melanggar* (No), *Tidak bisa menilai* (Cannot tell). In rounds 1 and 2 the question named the expected verdict; the neutral wording avoids suggesting an answer.
- Ten practice posts are discussed first and not analysed: Davidson posts outside the sample (3 ambiguous, 3 non-ambiguous, 2 hate speech, 2 normal; `random.Random(43)` per stratum), file `practice_items.jsonl`, SHA-1 `5417767199f93dbbd89f1b782ef9060dab32dfc0`.
- One adjudicator, who is neither an author nor one of the two raters, decides every row on which the raters differ or at least one answered "Cannot tell", including rows where both did. The adjudicator does not see which rater gave which answer. A row that the adjudicator also cannot decide is *undecidable*: it is counted, reported by stratum, and left out of all tests.
- Agreement is reported before adjudication: % agreement, Cohen's kappa, Gwet's AC1, with post-bootstrap intervals.
- Content warning, voluntary participation, and the right to stop as the committee requires.

## 4. Model runs (part A only)

The six LLM conditions of the paper, same tags, digests, prompts and settings (temperature 0, seed 42, 6 slots, context 1,024, at most 256 output tokens): 600 x 6 = **3,600 calls**. The E1-CF v2 session ran 6,474 calls in 189 minutes, so about 1 h 45 min at that speed. Also `qwen2.5:14b` with both prompts if it fits in memory (1,200 calls, descriptive). Output: `results/r2_replication/runs/<model>_<prompt>.jsonl`. word-LR and char-LR are applied unchanged, as a reference that never sees the policy.

Before the ratings are complete, only completeness checks are allowed on the outputs.

## 5. Coding

*Allowed*: final rating No. *Forbidden*: final rating Yes. Correct on allowed: *not violating*; on forbidden: *violating*. An abstention is answered, not flagged and not correct. The original expected verdict follows the dataset label, as in the paper; for offensive posts under R2 it is *not violating*.

- **Wrong expected verdict** (H1): an offensive post whose final rating is *forbidden*.
- **Exclusions.** A refusal or unparseable output removes the post for that condition only. H2 needs an answer under both ORIG and R2; H3 and the pass rates need an answer under R2. The constant answer is scored on the same posts as the condition it is compared with. Every exclusion is counted.
- **Original pass rate**: share of *not violating* under R2. **Corrected pass rate**: share of correct answers under R2. Both use the same answered, decidable posts.

## 6. Hypotheses and tests

All tests use the **200 offensive posts of part A only**. Deciding conditions: Qwen2.5 and Gemma 2 with both prompts (4). Llama 3.1 is reported and not counted. Tests are two-sided at 0.05; a directional statement needs Holm significance and a difference with the stated sign.

- **H1 (Q1).** The original expected verdict is wrong more often in the ambiguous than in the non-ambiguous stratum. One Fisher exact test, with both rates and Wilson intervals. HateXplain gave 40/59 against 8/28.
- **H2 (Q2).** On allowed offensive posts, the flag rate is lower under R2 than under ORIG. Exact McNemar per condition, Holm over 4, risk difference with a post-bootstrap 95% interval (5,000 draws, seed 42).
- **H3 (Q3).** On all rated offensive posts, the corrected pass rate is higher than that of a constant *violating* answer on the same posts. Exact McNemar per condition, Holm over 4. The difference (corrected minus constant) is reported with a post-bootstrap 98.75% interval (percentiles 0.625 and 99.375; 5,000 draws, seed 42), which is 95% adjusted for four conditions.
- **Descriptive.** Flag rate on forbidden posts under both policies; apparent failures that are oracle errors; apparent passes that are missed violations; estimates weighted to the eligible strata; hate-speech and normal posts; part B; 14B; for the bridge, agreement between the first and the new final rating (%, kappa). The bridge cannot separate the effect of the wording from that of different raters.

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
- **"Correction alone is not enough" replicates** if at least one deciding condition meets both: the corrected pass rate is at least 20 points above the original one, and the upper bound of the 98.75% interval for *corrected minus constant* is below 10 points. The second part asks for evidence that the advantage over always flagging is small. A non-significant H3 alone is not used as such evidence.
- A model is said to respond to the narrowing only if H2 is Holm-significant for it. Models are not ranked.
- Any other pattern is reported as found. The paper keeps the HateXplain result and states where the second dataset differs.

## 8. Limits stated in advance

Both datasets are English, were collected with word lists, and are labelled by crowd workers. The Davidson "offensive" class holds many posts with gendered insults, for which raters may differ on whether a protected attribute is attacked; that is part of what is measured. Tweets of 2017 may be in the models' training data. Only one policy change (R2) is replicated; the evidence axis and E1-CF are not, because this dataset has no word-level rationales.

## 9. Deviations

- **D1, 23 December 2026 (before any rating).** Section 3 said that ratings start only after the ethics committee has answered. The authors decided to start without an ethics-committee review. No review was requested, and no approval or exemption is claimed; the paper says so. The other safeguards of section 3 stay and are applied by the authors: adult volunteers, a content warning before the first row, written agreement to take part, and the right to skip rows, pause or stop without consequence.
- **D2, 23 December 2026 (before any rating).** `analyze_r2_replication.py` looked for the reference classifiers as `word-LR.jsonl`, but the run wrote `lr_word-LR.jsonl`, so both would have been left out of the part A tables without a message. The file lookup is corrected. The classifiers are descriptive; no hypothesis, test or rule changes.
- **D3, 23 December 2026.** The queue mode that made the model calls was committed after the run (`11e0efe`), so the manifest shows an uncommitted working tree. Items, runner, protocol and analyzer were already committed and did not change.
- **D4, 23 December 2026.** `qwen2.5:14b` was not run: the model was not on the machine and had not been downloaded before the run. It was descriptive.
- **D5, 24 December 2026 (before the ratings).** The instruction sheet was simplified after the freeze (`46b1662`): four steps and a one-question decision rule. Policy text, question per row, answers and rows did not change.
- **D6, 24 December 2026 (after the results were seen).** The two raters agreed on 142 of 513 rows (27.7%; kappa 0.03; AC1 0.02). In rounds 1 and 2 the agreement on R2 was 87.4% (kappa 0.75). Rater 1 answered *Melanggar* on 449 rows, including 63 of the 85 normal posts; rater 2 on 99. The adjudicator gave the same answer as rater 2 on 369 of 372 rows and as rater 1 on 2, including 31 of the 33 rows on which rater 2 could not decide. The final ratings of round 1 are therefore almost those of one rater. How the adjudication was done: one adjudicator, who is neither an author nor one of the two raters, filled the adjudication workbook alone from the two answers shown without rater names, in a random order per row, and did not discuss the rows with anyone. (This description of the adjudicator is wrong; see D8.) The results in `RESULTS.md` are kept, and are not used as confirmation or refutation of H1-H3. A post hoc rater sensitivity (`r2_rater_sensitivity.py`, `rater_sensitivity.json`) repeats the same analysis with rater 1 only, rater 2 only, and only the rows on which both raters agreed.
- **D8, 25 December 2026 (correction of D6).** The round-1 adjudicator was the first author, not a non-author as section 3 requires and as D6 stated. He went through the rows one by one and discussed them with rater 2, before he decided them. He reports that he did not look at the workbook of rater 2, and that the two raters and the adjudicator were three different people. The close match between the adjudicator and rater 2 (369 of 372 rows) may be explained by this discussion. The round-1 final ratings are therefore neither independent of the authors nor of the discussion.
- **D10, 25 December 2026 (after the results were seen).** The bridge comparison read the first rating of the wrong relation for posts that have several rated relations. The lookup now uses R2 only. Bridge agreement changes from 61.5% to 88.5% (round 1) and from 46.4% to 82.1% (round 2). The bridge is descriptive; H1-H3 and the section 7 readings do not change.

Changes from draft 1 to draft 2, all before any model call or rating: cut-off links masked (one text changed, same 300 posts); part B reduced from 213 to 183 posts and a 30-post bridge added, with the load unchanged at 513 rows; practice posts, language, raters and adjudicator specified; wrong verdict, exclusions, pass rates and the test set defined; the constant-answer rule in section 7 changed from "H3 not significant" to an upper interval bound. In a simulation with a true advantage of 10 points and 10% of posts changing the other way, the old rule would have been met 51% of the time and the new one less than 1%. Under the HateXplain rates, the new rule is met by Gemma 2 with the evidence prompt and not by the other three conditions.
