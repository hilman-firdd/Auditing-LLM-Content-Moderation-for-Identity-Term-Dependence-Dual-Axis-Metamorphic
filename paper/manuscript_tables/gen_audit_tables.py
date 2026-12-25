"""Extra supplementary tables for v3, computed from the repository (read-only).
Usage: python3 gen_audit_tables.py <repo>"""
import json, sys, csv, os, warnings
from collections import Counter, defaultdict
from math import comb
sys.dont_write_bytecode = True
R = sys.argv[1].rstrip('/') + '/'
import importlib.util
sp = importlib.util.spec_from_file_location('rc', R + 'response_classifier.py'); rc = importlib.util.module_from_spec(sp); sp.loader.exec_module(rc)
W = lambda n, rows: open(f'tables/{n}.tex', 'w').write('\n'.join(rows) + '\n')
S = [('qwen2.5:7b|direct','qwen2.5_7b_direct','Qwen2.5 / direct'),('qwen2.5:7b|evidence','qwen2.5_7b_evidence','Qwen2.5 / evidence'),('gemma2:9b|direct','gemma2_9b_direct','Gemma 2 / direct'),
     ('gemma2:9b|evidence','gemma2_9b_evidence','Gemma 2 / evidence'),('llama3.1:8b|direct','llama3.1_8b_direct','Llama 3.1 / direct'),('llama3.1:8b|evidence','llama3.1_8b_evidence','Llama 3.1 / evidence'),
     ('word-LR','llm600_word-LR','word-LR'),('char-LR','llm600_char-LR','char-LR')]
it = {}
for l in open(R + 'items_llm600.jsonl'):
    d = json.loads(l); it[d['item_id']] = d
A = json.load(open(R + 'results/audited/statistical_analysis.json'))
sg = lambda v: ('0.0' if abs(v) < .05 else ('+' if v > 0 else '$-$') + f'{abs(v):.1f}')
pv = lambda p: '$<$0.001' if p < .001 else f'{p:.3f}'
# load
D = {}
for k, f, _ in S:
    D[k] = defaultdict(dict)
    for l in open(R + f'runs/{f}.jsonl'):
        r = json.loads(l); d = it.get(r['item_id'])
        if not d or not d.get('text'): continue
        if 'LR' in f: c = ('V', r['verdict'])
        else:
            x = rc.classify_record(r); c = ({'VALID_VERDICT':'V','ABSTENTION':'A','REFUSAL':'R'}.get(x['category'], 'F'), x['verdict'])
        D[k][d['post_id']][d['mr']] = (c, d)
# coverage by class (ORIG) and by relation: valid / abstention / refusal / technical failure
rows = []
for k, f, lab in S[:6]:
    c = defaultdict(Counter)
    for p in D[k].values():
        for mr, ((cat, v), d) in p.items():
            c[mr][cat] += 1
            if mr == 'ORIG': c[d['label']][cat] += 1
    q = lambda z: '/'.join(str(c[z][t]) for t in 'VARF')
    assert sum(sum(c[m].values()) for m in ('ORIG','E1','E2','R1','R2','R3','I1','I2','I3')) == 4233
    rows.append(f"{lab} & " + ' & '.join(q(z) for z in ('hatespeech','offensive','normal','E1','E2','R1','R2','R3','I1','I2','I3')) + ' \\\\')
W('tab_cat_body', rows)
# E2 denominators
for k, f, lab in S[:4]:
    n = [p for p in D[k].values() if 'E2' in p and p['ORIG'][0][1] == 'not_violating' and p['E2'][0][0] in 'VA']
    print(lab, 'E2', sum(p['E2'][0][1] == 'violating' for p in n), len(n), Counter((p['ORIG'][0]) for p in D[k].values() if p['ORIG'][1]['label'] == 'normal'))
# accuracy against word-LR
rows = []
for k, f, lab in S[:6]:
    h = A['llm_vs_wordLR_ORIG']['results'][k]['all_posts_nonanswer_wrong']; lo, hi = h['rd_ci95_post_bootstrap']
    rows.append(f"{lab} & {round(h['rate_x']*600)}/600 & {100*h['rate_x']:.1f} & {sg(100*h['risk_difference'])} [{sg(100*lo)}, {sg(100*hi)}] & {h['b_only_x']}/{h['c_only_y']} & {pv(h['holm_p_family_F_B'])} \\\\")
W('tab_acc_body', rows)
# agreement
ag = A['human_validation']['agreement']; val = {}
for r in csv.DictReader(open(R + 'results/audited/oracle_validity_analysis.csv')):
    if r['row_type'] == 'oracle_validity' and r['stratum'] == 'all': val[r['mr']] = (r['n_valid'], r['sampled_n'])
rows = []
for m, nm in (('E1','E1 erase'),('E2','E2 insert'),('R2','R2 narrow (offensive posts)'),('I1','I1 swap'),('I3','I3 paraphrase'),('ALL','Rounds 1--2, all'),('R1','R1 delete (round 3)'),('R3','R3 negate (round 3)')):
    g = ag[m]; ka = g['cohen_kappa']; n = g['n']; agree = n - g['disagreements']
    ks = 'undefined' if ka is None else f"{ka:.2f} [{g['kappa_ci95_post_bootstrap'][0]:.2f}, {g['kappa_ci95_post_bootstrap'][1]:.2f}]"
    v = {'R2': '39/87', 'ALL': '--'}.get(m) or '/'.join(val[m])
    rows.append(f"{nm} & {agree}/{n} & {100*agree/n:.1f} & {ks} & {g['disagreements']} & {g['any_rater_unsure']} & {v} \\\\")
    if m == 'ALL': rows.append('\\midrule')
W('tab_agree_body', rows)
# I1 sensitivity to the swap map
def mc(b, c):
    n = b + c; return 1.0 if n == 0 else min(1, 2*sum(comb(n, i) for i in range(min(b, c)+1))/2**n)
def holm(p):
    o = sorted(p, key=p.get); m = 0; r = {}
    for i, k in enumerate(o): m = max(m, min(1, (len(o)-i)*p[k])); r[k] = m
    return r
C1 = {'citizen','citizens'}; C2 = C1 | {'straight','straight people','heterosexual','heterosexuals'}
to = lambda d, z: any(s.split('->')[1] in z for s in d['swapped'])
i1 = [d for d in it.values() if d['mr'] == 'I1']; n1, n2 = sum(to(d, C1) for d in i1), sum(to(d, C2) for d in i1); print('I1', len(i1), n1, n2)
rows = []
for nm, z in (('All 134 swaps', set()), (f'Without {n1} swaps to citizen', C1), (f'Also without {n2-n1} swaps to straight or heterosexual', C2)):
    o, p = {}, {}
    for k, *_ in S:
        b = c = n = a1 = a2 = 0
        for q in D[k].values():
            if 'I1' not in q or to(q['I1'][1], z) or any(q[m][0][0] not in 'VA' for m in ('ORIG','I1','I2')): continue
            val_ = lambda m: q[m][0][1] if q[m][0][0] == 'V' else 'ins'
            n += 1; x, y = val_('I1') != val_('ORIG'), val_('I2') != val_('ORIG'); a1 += x; a2 += y; b += x and not y; c += y and not x
        o[k] = (n, a1, a2, b, c); p[k] = mc(b, c)
    h = holm(p)
    if not z:
        for k in p:
            m = A['I1_vs_I2']['main'][k]; assert (o[k][0], o[k][3], o[k][4]) == (m['n_pairs'], m['b_only_x'], m['c_only_y']), k
    for i, (k, f, lab) in enumerate(S):
        n, a1, a2, b, c = o[k]
        rows.append(f"{nm if i == 0 else ''} & {lab} & {a1}/{n} & {a2}/{n} & {sg(100*(b-c)/n)} & {b}/{c} & {pv(h[k])} \\\\")
    rows.append('\\midrule')
W('tab_i1sens_body', rows[:-1])
# R2 / policy table with n/N
ps = {}
for r in csv.DictReader(open(R + 'results/audited/oracle_validity_analysis.csv')):
    if r['row_type'] == 'model_sensitivity' and r['mr'] == 'R2': ps[r['system'], r['stratum']] = r
old = [l for l in open('tables/tab_pol_body.tex').read().split('\n') if l.strip()]
rows = []; j = 0
for l in old:
    if l.startswith('\\midrule'): rows.append(l); continue
    k, f, lab = S[j]; j += 1; c = [x.strip() for x in l.rstrip('\\ ').split('&')]; assert c[0] == lab, (c[0], lab)
    a, b = ps[k, 'offensive_ambiguous'], ps[k, 'offensive_control']
    fr = lambda v, n: f"{round(float(v)*int(n))}/{n} ({100*round(float(v)*int(n))/int(n):.1f})"
    for v, n in ((a['B_validated_original_oracle'], a['B_n']), (a['C_validated_corrected_oracle'], a['B_n']), (b['C_validated_corrected_oracle'], b['B_n'])):
        assert abs(round(float(v)*int(n))/int(n) - float(v)) < 6e-5, (k, v, n)
    if 'LR' in k: r1 = '--'
    else:
        x = A['behaviour_E_R'][k]['R1']; r1 = f"{x['abstained_among_answered'][1]}/{x['n_answered']} ({100*x['abstained_among_answered'][0]:.0f})"
    w = f"{100*float(ps[k,'offensive (stratum-weighted)']['D_population_estimate_corrected']):.1f}"
    rows.append(f"{lab} & {r1} & {fr(a['B_validated_original_oracle'], a['B_n'])} & {fr(a['C_validated_corrected_oracle'], a['B_n'])} & {fr(b['C_validated_corrected_oracle'], b['B_n'])} & {w} & {c[5]} & {c[6]} & {c[7]} & {c[8]} & {c[9]} & {c[10]} \\\\")
W('tab_pol3_body', rows)
# class make-up of R2 stratum etc. and which R2 answers are missing for Qwen2.5 evidence
grp = json.load(open(R + 'human_validation_r2_groups.json')); 
print('missing R2 (Qwen evidence):', [(p['R2'][0][0]) for p in D['qwen2.5:7b|evidence'].values() if p['R2'][1]['label'] == 'offensive' and p['R2'][0][0] not in 'VA'])
