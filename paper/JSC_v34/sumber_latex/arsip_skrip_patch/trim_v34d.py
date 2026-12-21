p='/home/claude/v34/src/JSC_Manuscript_Firdaus_v34.tex'
s=open(p).read()
def rep(o,n,cnt=1):
    global s
    assert s.count(o)==cnt,(s.count(o),o[:90])
    s=s.replace(o,n)
rep("A rerun of these 822 items under the common setting gave the same response category for every item and one different R2 verdict; the quoted words were identical for 808 items, and none of the 14 differences quotes an erased word. With the rerun every table and figure stays the same; only unreported R2 values move (Qwen2.5 direct, answered responses: hate-speech stratum 79.0 to 78.5\\%, all R2 items 70.8 to 70.7\\%).",
    "A rerun of these 822 items under the common setting gave the same response category for every item, one different R2 verdict, and identical quoted words for 808 items; with it every table and figure stays the same, and only unreported R2 values move (by at most 0.5 points).")
open(p,'w').write(s); print('ok')
