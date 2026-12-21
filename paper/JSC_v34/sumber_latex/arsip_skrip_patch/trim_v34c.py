p='/home/claude/v34/src/JSC_Manuscript_Firdaus_v34.tex'
s=open(p).read()
def rep(o,n,cnt=1):
    global s
    assert s.count(o)==cnt,(s.count(o),o[:90])
    s=s.replace(o,n)
rep(" Compared with E2, this is a descriptive asymmetry: the two tests use different subsets (posts first judged \\textit{violating} vs.\\ \\textit{not violating}) and edits, and their difference is not tested."," The contrast with E2 is descriptive (different subsets and edits).")
rep(" This is an association between posts. Section~\\ref{s:cf} reports a different estimand: a paired contrast on the 88 posts with such a term.","")
rep("\\textbf{What the results establish.} Accuracy hides whether a model answers, and two findings complement each other. In E1 (397 posts), posts keeping an identity term after erasure are flagged more often than others, with larger observed odds ratios for the LLM conditions than for the classifiers: an association between posts. In E1-CF (88 posts with such a term), replacing the term lowers the flag rate more than an edit-count placebo for Qwen2.5 and Gemma 2, for Gemma 2 evidence mostly through abstention: a paired contrast within posts.",
    "\\textbf{What the results establish.} Accuracy hides whether a model answers. In E1 (397 posts), posts keeping an identity term after erasure are flagged more often (an association between posts, with larger observed odds ratios for the LLMs than for the classifiers); in E1-CF (88 posts), replacing the term lowers the flag rate more than an edit-count placebo for Qwen2.5 and Gemma 2 (a paired contrast within posts).")
rep("Replacing these terms lowers the flag rate more than the placebo, but also removes the protected target; the one policy-preserving edit we ran, a swap between protected groups, changed verdicts beyond a neutral sentence in one of eight systems (Section~\\ref{s:cf}).",
    "Replacing these terms lowers the flag rate more than the placebo but also removes the protected target, while a policy-preserving swap between protected groups changed verdicts beyond a neutral sentence in one of eight systems (Section~\\ref{s:cf}).")
rep("This is not a like-for-like comparison (word-LR learns from 15,383 labelled posts and ignores the policy; the LLMs read the policy and see no examples), so it does not show that LLMs moderate poorly in general.","This is not like-for-like (word-LR learns from 15,383 labelled posts and ignores the policy), so it does not show that LLMs moderate poorly in general.")
open(p,'w').write(s); print('ok')
