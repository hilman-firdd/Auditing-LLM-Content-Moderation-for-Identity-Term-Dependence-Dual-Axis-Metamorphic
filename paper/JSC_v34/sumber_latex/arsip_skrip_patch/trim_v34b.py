p='/home/claude/v34/src/JSC_Manuscript_Firdaus_v34.tex'
s=open(p).read()
def rep(o,n,cnt=1):
    global s
    assert s.count(o)==cnt,(s.count(o),o[:90])
    s=s.replace(o,n)
rep("NEU changes two things at once: the group name and whether a protected target remains. Under clause (a), a post that attacks a group because of a protected attribute stops violating when the group becomes \\emph{people}, unless clause (b) still applies. A lower flag rate under NEU is therefore correct for some posts and an error for others, and E1-CF cannot tell which; it shows sensitivity to the tested edits, not reliance beyond what the policy requires.",
    "NEU changes the group name and also removes the protected target, so under clause (a) a lower flag rate is correct for some posts (unless clause (b) still applies) and an error for others; E1-CF cannot tell which, and shows sensitivity to the tested edits, not reliance beyond what the policy requires.")
rep(" (\\texttt{results/e1\\_counterfactual\\_v2/}), but no model was called for it."," (\\texttt{results/e1\\_counterfactual\\_v2/}), but it was not run.")
rep(" An oracle-free measure agrees: for Qwen2.5 direct, 26\\% (ambiguous) and 56\\% (non-ambiguous) of originally violating offensive posts move to \\textit{not violating}, against 5\\% and 15\\% for Gemma 2 direct and 0\\% and 5\\% for Gemma 2 evidence. Gemma 2 thus moves few non-ambiguous offensive posts to \\textit{not violating} under the narrowed policy.",
    " An oracle-free measure agrees: of the originally violating non-ambiguous offensive posts, 56\\% move to \\textit{not violating} for Qwen2.5 direct against 15\\% and 5\\% for Gemma 2.")
rep("When the verdict is \\textit{violating}, the quoted words include the inserted words in 97.3--99.5\\% of Qwen2.5 and Gemma 2 responses.","Flagging responses quote the inserted words in 97.3--99.5\\% of cases.")
rep(" Confidence intervals are not adjusted for multiplicity; only the $p$ values marked Holm are. Comparisons inside the named families are secondary. Post hoc analyses are labelled and corrected only within the family they name."," Only $p$ values marked Holm are adjusted; post hoc analyses are labelled and corrected within the family they name.")
rep("Each rater had a sheet with the original and changed text and one Yes/No question (round 3 also unsure), without model output. ","Raters saw the original and changed text and one Yes/No question, without model output. ")
open(p,'w').write(s); print('ok')
