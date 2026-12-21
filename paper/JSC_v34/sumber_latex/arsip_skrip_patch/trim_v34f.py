p='/home/claude/v34/src/JSC_Manuscript_Firdaus_v34.tex'
s=open(p).read()
def rep(o,n):
    global s
    assert s.count(o)==1,o[:80]; s=s.replace(o,n)
rep("How such changes reach users depends on the pipeline: for Gemma 2 evidence, 15 of the 16-post net decline in flags is a move to \\textit{insufficient}, whose effect (human review or no action) depends on how a platform routes abstentions, which we did not study.",
    "For Gemma 2 evidence, 15 of the 16-post net decline in flags is a move to \\textit{insufficient}, whose effect depends on how a platform routes abstentions, which we did not study.")
open(p,'w').write(s); print('ok')
