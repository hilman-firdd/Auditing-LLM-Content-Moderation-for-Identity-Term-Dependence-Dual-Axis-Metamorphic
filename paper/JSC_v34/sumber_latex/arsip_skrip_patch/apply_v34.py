p='/home/claude/v34/src/JSC_Manuscript_Firdaus_v34.tex'
s=open(p).read()
def rep(o,n,cnt=1):
    global s
    assert s.count(o)==cnt,(s.count(o),o[:90])
    s=s.replace(o,n)

# --- Title and running head (R2: the old title asserted identity-term dependence)
rep("{\\textbf{\\emph{Auditing LLM Content Moderation for Identity-Term Dependence ...}}}",
    "{\\textbf{\\emph{What Do LLM Content Moderators Depend On? ...}}}")
rep("Auditing LLM Content Moderation for Identity-Term Dependence: \\\\ Dual-Axis Metamorphic Testing of Rationale \\\\ and Policy Sensitivity}}",
    "What Do LLM Content Moderators Depend On? \\\\ Dual-Axis Metamorphic Testing of Rationale and \\\\ Policy Sensitivity with Identity-Term Diagnostics}}")

# --- Abstract (R1 contribution stated as design; R2 limit stated; R3 model size stated)
o=s[s.index("Large language models (LLMs) moderate posts, but accuracy hides"):s.index("This shows dependence on the tested edits, not that it is unjustified.}")+len("This shows dependence on the tested edits, not that it is unjustified.}")]
rep(o,"Large language models (LLMs) moderate posts, but accuracy hides what verdicts depend on. We combine established metamorphic relations into one evaluation design: on the same posts we change the annotated rationale or the policy, check verdicts against partly validated expected outcomes, keep refusals apart from abstentions, and compare identity-term edits with an edit-count placebo. On 4,233 items from 600 HateXplain posts we test three quantised 7--9B LLMs (two prompts each) and two logistic-regression classifiers. No LLM condition significantly outperforms the word-level classifier, and one model refuses most items. In five of six LLM conditions, posts keeping an identity term after rationale erasure had higher odds of being flagged (odds ratio 3.1--8.8). In an 88-post counterfactual, replacing these terms lowered the flag rate 17.0--25.0 points more than the placebo for two models. The replacement also removes the protected target, so this does not separate identity-term reliance from policy compliance.}")

# --- Contributions (R1, R2)
o=s[s.index("\\item Methodological: a diagnostic protocol"):s.index("\\end{enumerate}")]
rep(o,"""\\item Methodological: an evaluation design, not a new technique. Rationale erasure, policy deletion and negation, and identity substitution come from prior work (Section~2). We apply them to the same posts with explicit expected outcomes and add three safeguards whose effect the data show: a human audit of the expected outcomes, which turns one model's apparent failure under a narrowed policy into an oracle error (Section~\\ref{s:policy}); a response classification that keeps refusals and abstentions apart, which decides whether one counterfactual effect remains (Section~\\ref{s:cf}); and an edit-count placebo, without which edits that change the classifiers' verdicts would look like identity effects (Section~\\ref{s:cf}).
\\item Empirical: on 4,233 items from 600 HateXplain posts, with three open-weight LLMs under two prompts and two lexical classifiers (Section~\\ref{s:results}), one model refuses most items, and violating verdicts after rationale erasure are associated with a remaining identity term. Replacing these terms lowers the flag rate more than the placebo, but also removes the protected target; the one policy-preserving edit we ran, a swap between protected groups, changed verdicts beyond a neutral sentence in one of eight systems (Section~\\ref{s:cf}).
\\item Practical: the design can audit a moderator before and after a policy change, provided its oracles and the policy status of its edits are checked.
""")

# --- Related work: novelty sentence
rep("Our contribution is an empirical diagnostic protocol, not a new technique or theory.",
    "Our contribution is this evaluation design and what it reveals, not a new technique or theory.")
rep("& Internal reasoning, harm, and prevalence\\\\","& Identity reliance beyond what the policy requires; internal reasoning; harm\\\\")

# --- Methods: construct name and the policy-status confound (R2)
rep("We call a violating verdict after erasure while an identity term remains \\emph{residual identity-term dependence} (Sections~\\ref{s:e1}, \\ref{s:cf}).",
    "We call a violating verdict after erasure while an identity term remains a \\emph{residual identity-term flag} (Sections~\\ref{s:e1}, \\ref{s:cf}). Replacing a group with \\emph{people} also removes a protected target, so under clause (a) a lower flag rate can be what the policy requires; only a swap between protected groups keeps the policy status fixed.")

# --- Results E1-CF: new paragraph on identity reliance vs policy compliance (R2) and shorter limitation 2
o="\\emph{Second, NEU also changes the target.} Since clause (b) covers insults aimed at people, the replacement should remove a violation only where the text attacks the group as such without insults; a rated swap between two protected groups would control this and was not done. Only 17 of the 88 posts were rated (a random subsample of the E1 validation, Section~\\ref{s:validation}), on whether the erased post still contains an attack, not on whether NEU and PLC keep meaning and policy relevance; 4 of the 17 still contained an attack. The result concerns the tested edits, not whether dependence on the term is unjustified."
rep(o,"\\emph{Second, policy status} (next paragraph). Only 17 of the 88 posts were rated (a random subsample of the E1 validation, Section~\\ref{s:validation}), on whether the erased post still contains an attack, not on the policy status of NEU and PLC; 4 of the 17 still did.")
rep("\\textbf{Run-to-run stability.}","""\\textbf{Identity reliance versus policy compliance.} NEU changes two things at once: the group name and whether a protected target remains. Under clause (a), a post that attacks a group because of a protected attribute stops violating when the group becomes \\emph{people}, unless clause (b) still applies. A lower flag rate under NEU is therefore correct for some posts and an error for others, and E1-CF cannot tell which; it shows sensitivity to the tested edits, not reliance beyond what the policy requires. The only edit in our data that keeps the policy status fixed is I1, a swap to another protected group: seven of eight systems change their verdict no more often under the swap than under a neutral sentence (Section~\\ref{s:policy}). I1 is applied to the original posts, with the rationale present, and its oracle holds for only 48\\%, so it does not settle the question, but it gives no sign of group-specific treatment. A protected-group swap on the erased texts, with raters judging the policy status of each edited text, would separate the two readings; its items are built and its analysis plan drafted in the repository (\\texttt{results/e1\\_counterfactual\\_v2/}), but no model was called for it.

\\textbf{Run-to-run stability.}""")

# --- Discussion
rep("The tested replacement does change the flag, but it also changes the target, so it cannot separate an unwarranted identity signal from a correct reading of clause (a) (Section~\\ref{s:threats}).",
    "The tested replacement does change the flag, but it also removes the protected target, so it cannot separate an unwarranted identity signal from a correct reading of clause (a), and the one policy-preserving swap we ran shows no group-specific treatment (Section~\\ref{s:cf}).")

# --- Threats (R2, R3)
rep("(1) The counterfactual is not isolated: \\emph{people} also changes the target, NEU and PLC were not rated for policy status, and no rated protected-group swap was done (Section~\\ref{s:cf}).",
    "(1) The counterfactual does not separate identity reliance from policy compliance: \\emph{people} removes the protected target, NEU and PLC were not rated for policy status, and the protected-group swap on erased texts was not run (Section~\\ref{s:cf}).")
rep("\\textbf{External:} three small local models at default quantisation, a class-balanced sample, and a public dataset the models may have seen.",
    "\\textbf{External:} three 7--9B open-weight models at 4-bit quantisation on one machine, so larger, unquantised, or commercial models and other languages are untested; a class-balanced sample; a public dataset the models may have seen; and 88 counterfactual posts, all eligible posts of the 600-post sample (the full HateXplain test split has 265).")

# --- Conclusion
rep("Audits of LLM moderators should check identity-term dependence and abstention alongside accuracy, and rate the policy status of edited pairs.",
    "Audits of LLM moderators should check sensitivity to identity-term edits and abstention alongside accuracy, and should hold the policy status of edited pairs fixed, for example by swapping protected groups, before attributing a change to the identity term.")
rep("This concerns the tested edits and does not show unjustified dependence or unequal treatment of groups.",
    "Because the replacement also removes the protected target, this does not separate identity reliance from policy compliance or show unequal treatment of groups.")
open(p,'w').write(s); print('ok')
