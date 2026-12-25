# Auditing verdict sensitivity and test oracles in LLM content moderation

> **Content warning.** The data files contain hateful and offensive posts from public research datasets. Use them for research only.

Items, prompts, raw model responses, human ratings (without rater identity), protocols and analysis code. The reported numbers are computed from the stored responses; **no model call is needed**.

## Set-up
```
pip install numpy==2.5.4 pandas==3.1.1 scipy==1.18.1 scikit-learn==1.9.1 statsmodels==0.15.0 openpyxl==3.1.5 requests==2.34.2 matplotlib==3.11.2 pytest
python -m pytest -q tests
```
Two tests need a git repository and are skipped in a copy without one. The replication analysis checks that its protocol is committed; in a copy without git, use the stored JSON files or run it with `--allow-draft`, which marks the output.

## Studies

| Study | Protocol | Items and responses | Analysis | Result files |
|---|---|---|---|---|
| Main test, 600 HateXplain posts, 4,233 items per system | none | `items_llm600.jsonl`, `runs/` | `audit_metrics.py` | `results/audited/` |
| R2, allowed and forbidden posts separately (post hoc) | none | same | `r2_two_sided.py` | `results/audited/r2_two_sided.json` |
| Identity-term counterfactual, 88 posts | `results/e1_counterfactual/PROTOCOL.md` | same folder | `analyze_e1_counterfactual.py` | `analysis.json` |
| Identity-term counterfactual, 265 posts | `results/e1_counterfactual_full/PROTOCOL.md` | same folder | `analyze_e1_counterfactual.py --dir results/e1_counterfactual_full`, `analyze_e1cf_full_extras.py` | `analysis.json`, `extras.json` |
| Replication of the R2 oracle audit, second dataset | `results/r2_replication/PROTOCOL.md`, `PROTOCOL_ROUND2.md` | same folder | `analyze_r2_replication.py`, `analyze_r2_round2.py`, `r2_rater_sensitivity.py`, `r2_replication_extras.py` | `analysis.json` (first rating), `round2/` (second rating, primary) |
| Repeated runs | none | `runs_repeat/`, `runs_uniform/` | `analysis_repeats.py` | `results/repeats/` |

### How to read the counterfactual result
The protocols of the counterfactual test name the outcome of a met decision rule "support for a causal role of residual identity terms". That label is kept in the dated protocols and in the JSON files as the record of the plan. **It is not the claim made now.** The result shows that flag rates are sensitive to the tested edits: the edits can also remove the protected target, change the policy status of a post, or lead a model to abstain, and the edited texts were not rated. For Gemma 2 with the evidence prompt, 58 of 62 lost flags are abstentions, and the difference on pairs with two valid verdicts is 2.5 points (Holm p = 0.125).

Section 9 of both replication protocols lists every deviation. Times marked WIB are UTC+7.

### Present here but not reported as results in the manuscript
- **Swap between two protected groups** (`results/e1_counterfactual_v2/`): the responses are collected, the human ratings are not complete, and no result has been computed.
- **Prompt ablation** (`runs_ablation/`, `results/ablation/`): two intermediate prompts for Qwen2.5 and Gemma 2, exploratory.
- `runs_rl/` and `results/_sebelum_refusal/`: earlier handling of refusals, replaced by `response_classifier.py`.
- `results/extra_models/`: empty; no further model was run.

## Tables
The supplementary tables S1 to S17 are in `supplement/`; Table S17 names the result files and the script of every table.

Generators are in `paper/`. They read result files; no number is typed by hand.

| Script | Tables |
|---|---|
| `paper/gen_tables.py` | coverage, oracle validity, E1, policy tests |
| `paper/manuscript_tables/gen_counterfactual_table.py` | the two main counterfactual tables: H1 with abstention as not flagged; lost flags and H1 on valid pairs |
| `paper/manuscript_tables/gen_full_tables.py` | counterfactual by sample (with S1), transitions, sensitivity, and the figure |
| `paper/manuscript_tables/gen_audit_tables.py`, `gen_v4_tables.py` | supplementary tables, E2, I3 |
| `paper/manuscript_tables/gen_replication_tables.py` | R2 on both datasets; causes of the apparent failures on ambiguous posts; both ratings of the replication |

## Human ratings
Raters are not named. Instructions and answers are in Indonesian and the posts are in English: *Ya / Tidak* = yes / no; *Melanggar / Tidak melanggar / Tidak bisa menilai* = violates / does not violate / cannot tell.

## Calling the models again
Needs Ollama; expect several hours. `run_all.sh` runs the main test (Gemma 2 writes the I3 paraphrases, Qwen2.5 judges them); `run_queue.sh e1cf_full` and `run_queue.sh r2_replication` run the later studies. Finished items are not asked again. Manifests record model digests, quantisation, settings and package versions.

## Data sources
- HateXplain, `github.com/hate-alert/HateXplain`, commit `01d7422`, MIT licence.
- Davidson et al. (2017), `github.com/t-davidson/hate-speech-and-offensive-language`, commit `cb50f7e`, MIT licence. User names and links are masked here.
