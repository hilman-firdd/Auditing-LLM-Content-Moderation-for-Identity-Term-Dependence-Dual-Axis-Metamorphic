# ACI v5: change in the reading of R2 (22 December 2026)

No raw response, rating or earlier result file changes. Only the interpretation of R2 changes.

**What v4 said.** Correcting 40 of 59 expected verdicts raised the pass rate of Gemma 2 (direct) from 5/59 to 45/59, so most of the apparent policy failure was an oracle error.

**What was missing.** A moderator that always answers *violating* passes the same 40 of 59 after correction. Weighted to the 200 offensive posts it reaches 40.1%, the same as Gemma 2 with the evidence prompt. The corrected pass rate therefore does not show that Gemma 2 follows the narrowed policy.

**What v5 reports** (`r2_two_sided.py`, post hoc, 87 rated posts):

| System | Allowed: correct | Allowed: flagged, original to narrowed | Still forbidden: correct |
|---|---|---|---|
| Qwen2.5 direct | 29/39 | 26 to 10 | 35/48 |
| Qwen2.5 evidence | 22/38 | 30 to 15 | 39/47 |
| Gemma 2 direct | 9/39 | 35 to 26 | 48/48 |
| Gemma 2 evidence | 0/39 | 38 to 31 | 48/48 |

The original expected verdicts also counted 13 and 8 missed violations of Qwen2.5 as passes.
