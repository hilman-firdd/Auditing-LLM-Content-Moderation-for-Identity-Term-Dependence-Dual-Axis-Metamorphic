"""Three table bodies: R2 on both datasets (tab_twoside6_body.tex), causes of the apparent failures on ambiguous posts
   (tab_causes_body.tex), and both ratings of the replication (tab_repl_body.tex).
   python3 paper/manuscript_tables/gen_replication_tables.py . [out_dir]"""
import json, sys, math
def wil(k,n,z=1.959963984540054):
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d; return c-h,c+h
from pathlib import Path
OUT=Path(sys.argv[2]) if len(sys.argv)>2 else Path(__file__).resolve().parent/'tables'
R=sys.argv[1]+'/results/r2_replication/'; L=lambda p: json.load(open(R+p))
f=lambda k,n: f"{k}/{n} ({100*k/n:.0f})"
def hatexplain():
    X=json.load(open(sys.argv[1]+'/results/audited/r2_two_sided.json'))['systems']; out=[]
    for n in ('Qwen2.5 / direct','Qwen2.5 / evidence','Gemma 2 / direct','Gemma 2 / evidence','Constant: always violating','word-LR','char-LR'):
        e=X[n]['all_rated']; a,v=e['allowed'],e['violates']; p,q=a['policy_effect'],v['policy_effect']
        out.append(f"{n} & {f(a['pass'],a['n'])} & {p['flagged_original_policy']} to {p['flagged_narrowed_policy']} & {f(v['pass'],v['n'])} & {q['flagged_original_policy']} to {q['flagged_narrowed_policy']} & {e['failures_from_oracle_error']} of {e['apparent_failures']} & {e['passes_that_are_missed_violations']} of {e['apparent_passes']} \\\\")
    return '\n'.join(out)
old=hatexplain()
D=L('round2/analysis_round2.json')['descriptive_part_a']; rows=[]
for n,k in (('Qwen2.5 / direct','qwen2.5_7b_direct'),('Qwen2.5 / evidence','qwen2.5_7b_evidence'),('Gemma 2 / direct','gemma2_9b_direct'),('Gemma 2 / evidence','gemma2_9b_evidence'),('Constant: always violating','constant_violating'),('word-LR','word-LR'),('char-LR','char-LR')):
    e=D[k]; a,v=e['offensive_two_sides']['allowed'],e['offensive_two_sides']['violates']; assert (a['n'],v['n'],a['pairs'],v['pairs'])==(183,15,183,15)
    rows.append(f"{n} & {f(a['pass'],183)} & {a['flagged_original_policy']} to {a['flagged_narrowed_policy']} & {f(v['pass'],15)} & {v['flagged_original_policy']} to {v['flagged_narrowed_policy']} & {e['failures_from_oracle_error']} of {e['apparent_failures']} & {e['passes_that_are_missed_violations']} of {e['apparent_passes']} \\\\")
E=' & '*6
(OUT/'tab_twoside6_body.tex').write_text('\\textit{HateXplain (39 allowed, 48 forbidden)}'+E+'\\\\\n'+old+'\n\\midrule\n\\textit{Davidson et al. (183 allowed, 15 forbidden)}'+E+'\\\\\n'+'\n'.join(rows)+'\n')
H=json.load(open(sys.argv[1]+'/results/audited/r2_two_sided.json'))['systems']; X2=L('round2/extras_round2.json'); O=X2['oracle_error_ambiguous']['davidson_part_a']
c=H['Constant: always violating']['ambiguous']; pc=lambda k,n: f"{k} of {n} ({100*k/n:.1f})"
rows=[f"Expected verdict wrong & {pc(c['failures_from_oracle_error'],c['n_answered'])} & {pc(O['wrong'],O['n'])} \\\\"]   # the constant fails exactly where the original verdict is not_violating
for n,k in (('Qwen2.5 / direct','qwen2.5_7b_direct'),('Qwen2.5 / evidence','qwen2.5_7b_evidence'),('Gemma 2 / direct','gemma2_9b_direct'),('Gemma 2 / evidence','gemma2_9b_evidence')):
    a,b=H[n]['ambiguous'],X2['ambiguous_part_a'][k]; rows.append(f"{n} & {pc(a['failures_from_oracle_error'],a['apparent_failures'])} & {pc(b['failures_from_oracle_error'],b['apparent_failures'])} \\\\")
rows.insert(1,'\\midrule'); (OUT/'tab_causes_body.tex').write_text('\n'.join(rows)+'\n')
yn=lambda b:'yes' if b else 'no'; out=[]
def row(n,h,r):
    a,b=h['ambiguous'],h['non_ambiguous']; w=wil(a['wrong'],a['n']); p=h['fisher_exact_p_two_sided']
    out.append(f"{n} & {a['wrong']}/{a['n']} ({100*a['rate']:.1f}) [{100*w[0]:.1f}, {100*w[1]:.1f}] & {b['wrong']}/{b['n']} ({100*b['rate']:.1f}) & {'$<$0.001' if p<.001 else f'{p:.3f}'} & {yn(r['oracle_finding_replicates'])} & {yn(r['correction_alone_not_enough_replicates'])} & {len([x for x in r['responds_to_the_narrowing_(H2_Holm_significant)'] if x[:4] in('qwen','gemm')])} of 4 \\\\")
for tag,an,se in (('Second','round2/analysis_round2.json','round2/rater_sensitivity_round2.json'),('First','analysis.json','rater_sensitivity.json')):
    A=L(an); row(f'{tag} rating, final'+(' (primary)' if tag=='Second' else ''),A['H1'],A['reading'])
    for k,t in (('agreed_rows_only','rows on which both raters agreed'),('rater1_only','rater 1 only'),('rater2_only','rater 2 only')):
        v=L(se)['variants'][k]; row(f'{tag} rating, {t}',v['H1'],v['reading'])
    if tag=='Second': out.append('\\midrule')
(OUT/'tab_repl_body.tex').write_text('\n'.join(out)+'\n')
print('written to', OUT)
