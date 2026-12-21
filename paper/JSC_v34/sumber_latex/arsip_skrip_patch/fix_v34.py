p='/home/claude/v34/src/JSC_Manuscript_Firdaus_v34.tex'
s=open(p).read()
def rep(o,n):
    global s
    assert s.count(o)==1,o[:80]; s=s.replace(o,n)
rep("posts keeping an identity term after rationale erasure had higher odds","posts keeping an identity term after rationale erasure had significantly higher odds")
rep("which turns one model's apparent failure under a narrowed policy into an oracle error","which shows that most of one model's apparent failure under a narrowed policy is an oracle error")
rep("while a policy-preserving swap between protected groups changed verdicts beyond a neutral sentence in one of eight systems","while a policy-preserving swap between protected groups changed verdicts significantly more than a neutral sentence in only one of eight systems")
rep("seven of eight systems change their verdict no more often under the swap than under a neutral sentence (Section~\\ref{s:policy}).","only Gemma 2 direct changes its verdict significantly more often under the swap than under a neutral sentence (Section~\\ref{s:policy}).")
rep("so it does not settle the question, but it gives no sign of group-specific treatment.","so it does not settle the question.")
rep(", and the one policy-preserving swap we ran shows no group-specific treatment (Section~\\ref{s:cf}).",", and the one policy-preserving swap we ran (I1) is significant for only one system (Section~\\ref{s:cf}).")
open(p,'w').write(s); print('ok')
