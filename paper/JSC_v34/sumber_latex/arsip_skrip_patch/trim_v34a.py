p='/home/claude/v34/src/JSC_Manuscript_Firdaus_v34.tex'
s=open(p).read()
def rep(o,n,cnt=1):
    global s
    assert s.count(o)==cnt,(s.count(o),o[:90])
    s=s.replace(o,n)
rep("On timing, the protocol file (\\url{results/e1_counterfactual/PROTOCOL.md}) states that it was fixed before any model call and carries the date 10 November 2026 without a time; the run log records the first counterfactual LLM call at 05:18:30 on that day (machine local time, written without a time zone); and the file was first committed on 16 November (c60d6c4). These records do not establish that the protocol text existed before the first call, and the protocol is not an external registration, so we call E1-CF a protocol-defined analysis, not a pre-registered one.",
    "The protocol file (\\url{results/e1_counterfactual/PROTOCOL.md}) is dated 10 November 2026, the day of the first counterfactual call, and was first committed on 16 November (c60d6c4); since this does not prove it preceded the calls, we call E1-CF protocol-defined, not pre-registered.")
rep("\\textbf{Prompt ablation (post hoc).} The evidence prompt has three parts: quote first, decide only from the quotes, and answer \\textit{insufficient} if the quotes do not settle the case. Adding them one at a time shows that Gemma 2's fall in accuracy (73.8\\% to 69.2\\%) and rise in abstention (8.0\\% to 15.9\\%) come mainly from the third part (accuracy $-2.7$ points, E1 flag rate $-4.8$ points; Holm $p<0.001$); for Qwen2.5 no step changes accuracy significantly.",
    "\\textbf{Prompt ablation (post hoc).} Adding the evidence prompt's three parts (quote first, decide only from the quotes, answer \\textit{insufficient} if they do not settle the case) one at a time shows that Gemma 2's fall in accuracy (73.8\\% to 69.2\\%) comes mainly from the third part ($-2.7$ points; Holm $p<0.001$).")
rep(" S1 was not recomputed, so the decision rule is not re-applied; and because the subset is selected on responses to the edited texts, it asks a narrower question: whether the verdict changes when the model commits to a verdict under both edits."," S1 was not recomputed, and the subset is selected on responses to the edited texts.")
rep(" These are one-way counts; the net difference also counts posts flagged only under NEU (Gemma 2 evidence: $b/c=18/2$; all PLC$\\to$NEU transitions are in Supplementary Table S1, supplementary file)."," All PLC$\\to$NEU transitions are in Supplementary Table S1.")
open(p,'w').write(s); print('ok')
