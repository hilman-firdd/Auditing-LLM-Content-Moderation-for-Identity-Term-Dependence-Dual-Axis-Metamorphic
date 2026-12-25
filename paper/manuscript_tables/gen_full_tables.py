"""Tables and Figure 2 for the 265-post E1-CF, generated from the repository JSON files.
Usage: python3 gen_full_tables.py <repo> <src_dir>"""
import json, sys, os
R, SRC = sys.argv[1], sys.argv[2]; T = os.path.join(SRC, 'tables')
full = json.load(open(f'{R}/results/e1_counterfactual_full/analysis.json'))['systems']
v1 = json.load(open(f'{R}/results/e1_counterfactual/analysis.json'))['systems']
ex = json.load(open(f'{R}/results/e1_counterfactual_full/extras.json'))
LLM = [('qwen2.5:7b|direct','Qwen2.5 / direct'),('qwen2.5:7b|evidence','Qwen2.5 / evidence'),('gemma2:9b|direct','Gemma 2 / direct'),
       ('gemma2:9b|evidence','Gemma 2 / evidence'),('llama3.1:8b|direct','Llama 3.1 / direct'),('llama3.1:8b|evidence','Llama 3.1 / evidence')]
LR = [('word-LR','word-LR'),('char-LR','char-LR')]
H, S = 'H1_PLC_minus_NEU', 'S1_PLCDEL_minus_DEL'
def sg(v, nd=1):
    s = f'{abs(100*v):.{nd}f}'
    return s if float(s) == 0 else ('+' if v > 0 else '$-$') + s
def exact(v, n):                    # the JSON files store four decimals; go back to k/n so that a value is rounded only once
    k = round(v * n); return k / n if abs(k / n - v) <= 6e-5 else v
def rd(h): return (h['b_only_x'] - h['c_only_y']) / h['n_pairs']
def cell(h):
    lo, hi = (exact(v, h['n_pairs']) for v in h['rd_ci95_post_bootstrap'])
    return f"{sg(rd(h))} [{sg(lo)}, {sg(hi)}]; {h['b_only_x']}/{h['c_only_y']}"
def hol(ps):                      # Holm recomputed from the exact p values (stored values are rounded)
    o = sorted(range(len(ps)), key=lambda i: ps[i]); out = [0]*len(ps); m = 0
    for r, i in enumerate(o): m = max(m, min(1, (len(ps)-r)*ps[i])); out[i] = m
    return out
def pv(p): return '$<$0.001' if p < .001 else f'{p:.3f}'
def fam(d, keys, c): return dict(zip(keys, hol([d[k][c]['mcnemar_exact_p'] for k in keys])))
six = [k for k, _ in LLM]; four = six[:4]
W = lambda n, rows: open(f'{T}/{n}.tex', 'w').write('\n'.join(rows) + '\n')
# main table
rows = []; hp, sp = fam(full, six, H), fam(full, six, S)
for k, l in LLM + LR:
    h, s = full[k][H], full[k][S]; lo, hi = (exact(v, h['n_pairs']) for v in h['rd_ci95_post_bootstrap'])
    rows.append(f"{l} & {h['n_pairs']} & {s['n_pairs']} & {100*exact(h['rate_x'], h['n_pairs']):.1f} & {100*exact(h['rate_y'], h['n_pairs']):.1f} & {sg(rd(h))} [{sg(lo)}, {sg(hi)}] & {h['b_only_x']}/{h['c_only_y']} & "
                f"{pv(hp[k]) if k in hp else '--'} & {cell(s)} & {pv(sp[k]) if k in sp else '--'} \\\\")
    if k in ('gemma2:9b|evidence', 'llama3.1:8b|evidence'): rows.append('\\midrule')
W('tab_cf265_body', rows)
# transitions
CAT = [('violating','flag'),('not_violating','not violating'),('ABSTENTION','insufficient'),('NA','refusal/other')]
rows = []
for k, l in LLM:
    t = {}
    for a, n in ex['S6_valid_only'][k]['transitions_PLC_to_NEU'].items():
        x, y = [z if z in ('violating','not_violating','ABSTENTION') else 'NA' for z in a.split('->')]
        t[x, y] = t.get((x, y), 0) + n
    assert sum(t.values()) == 265, (k, sum(t.values()), t)
    g = lambda x, y: t.get((x, y), 0)
    for i, (x, nm) in enumerate(CAT):
        c = [g(x, y) for y, _ in CAT]
        rows.append(f"{l if i == 0 else ''} & {nm} & " + ' & '.join(map(str, c)) + f" & {sum(c)} \\\\")
    h = full[k][H]; b, c = h['b_only_x'], h['c_only_y']; V, N, I = 'violating', 'not_violating', 'ABSTENTION'
    assert g(V,N)+g(V,I) == b and g(N,V)+g(I,V) == c
    vo = sum(g(x, y) for x in (V, N) for y in (V, N)); assert vo == ex['S6_valid_only'][k]['valid_only_H1']['n_pairs']
    rows.append(f" & \\multicolumn{{6}}{{p{{12.8cm}}}}{{\\emph{{pairs in H1: {h['n_pairs']}; flag lost $b$ = {b} (to not violating {g(V,N)}, to insufficient {g(V,I)}); flag gained $c$ = {c}; net $b-c$ = {b-c} (via insufficient {g(V,I)-g(I,V)}, via not violating {g(V,N)-g(N,V)}); both valid: {vo}}}}} \\\\")
    rows.append('\\midrule')
W('tab_trans265_body', rows[:-1])
# subsets
rows = []; hp, sp = fam(v1, six, H), fam(v1, six, S)
for i, (k, l) in enumerate(LLM + LR):
    h, s = v1[k][H], v1[k][S]
    rows.append(f"{'First 88 posts' if i == 0 else ''} & {l} & {h['n_pairs']} & {cell(h)} & {pv(hp[k]) if k in hp else '--'} & {s['n_pairs']} & {cell(s)} & {pv(sp[k]) if k in sp else '--'} \\\\")
rows.append('\\midrule')
n = {k: {H: ex['S8_new_posts_only']['results'][H][k], S: ex['S8_new_posts_only']['results'][S][k]} for k in six}
hp, sp = fam(n, four, H), fam(n, four, S)
for i, (k, l) in enumerate(LLM):
    h, s = n[k][H], n[k][S]
    rows.append(f"{'Other 177 posts' if i == 0 else ''} & {l} & {h['n_pairs']} & {cell(h)} & {pv(hp[k]) if k in hp else '--'} & {s['n_pairs']} & {cell(s)} & {pv(sp[k]) if k in sp else '--'} \\\\")
rows.append('\\midrule')
hp, sp = fam(full, six, H), fam(full, six, S)
for i, (k, l) in enumerate(LLM):
    h, s = full[k][H], full[k][S]
    rows.append(f"{'All 265 posts' if i == 0 else ''} & {l} & {h['n_pairs']} & {cell(h)} & {pv(hp[k])} & {s['n_pairs']} & {cell(s)} & {pv(sp[k])} \\\\")
for k, l in (('word-LR', 'word-LR'), ('char-LR', 'char-LR')):
    h, s = full[k][H], full[k][S]
    rows.append(f" & {l} & {h['n_pairs']} & {cell(h)} & -- & {s['n_pairs']} & {cell(s)} & -- \\\\")
W('tab_cfsub_body', rows)
# sensitivity
s4k = [k for k in full[four[0]] if k.startswith('S4')]; print('S4 keys', s4k, {k: str(full[four[0]][k])[:300] for k in s4k})
rows = []
def block(name, h, s=None, keys=four, first=True):
    hp = dict(zip(keys, hol([h[k]['mcnemar_exact_p'] for k in keys]))); sp = dict(zip(keys, hol([s[k]['mcnemar_exact_p'] for k in keys]))) if s else {}
    for i, (k, l) in enumerate(LLM[:4]):
        rows.append(f"{name if i == 0 else ''} & {l} & {h[k]['n_pairs']} & {cell(h[k])} & {pv(hp[k])} & {cell(s[k]) if s else '--'} & {pv(sp[k]) if s else '--'} \\\\")
    rows.append('\\midrule')
block('Two valid verdicts only', {k: ex['S6_valid_only'][k]['valid_only_H1'] for k in four})
s4 = {}
for k in six:
    d = full[k][s4k[0]]; s4[k] = d if 'n_pairs' in d else next(v for v in d.values() if isinstance(v, dict) and 'n_pairs' in v)
block('Without 4 posts rated as still attacking', s4, keys=six)
for tag, nm in (('core', 'Without posts matched only by black, white, man'), ('extended', 'Also without posts matched only by their plurals')):
    r = ex['S7_ambiguous_tokens'][tag]['results']; block(nm, r[H], r[S])
W('tab_sens_body', rows[:-1])
# Figure 2
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.family': 'Liberation Serif', 'font.size': 9, 'pdf.fonttype': 42, 'ps.fonttype': 42})
sets = [('First 88 posts', v1, 's', '#8a8984', 'white'), ('Other 177 posts', n, 'D', '#b0892f', '#b0892f'), ('All 265 posts', full, 'o', '#1f4e9c', '#1f4e9c')]
fig, ax = plt.subplots(1, 2, figsize=(6.3, 3.7), sharey=True)
for a, c, t in ((ax[0], H, 'H1: replacement (PLC − NEU)'), (ax[1], S, 'S1: deletion (PLCDEL − DEL)')):
    for y, (k, l) in enumerate(LLM):
        for j, (nm, d, m, col, fc) in enumerate(sets):
            h = d[k][c]; lo, hi = h['rd_ci95_post_bootstrap']; yy = y + (j - 1) * .25
            a.plot([100*lo, 100*hi], [yy, yy], color=col, lw=1.4, zorder=2)
            a.plot(100*rd(h), yy, m, color=col, mfc=fc, ms=5, zorder=3, label=nm if y == 0 else None)
    for y in range(5): a.axhline(y + .5, color='#e3e2dd', lw=.6, zorder=0)
    a.axvline(0, color='#444', lw=.9, zorder=1); a.set_title(t, fontsize=9.5); a.set_xlim(-37, 55)
    a.set_xlabel('Risk difference (percentage points)')
    for s_ in ('top', 'right', 'left'): a.spines[s_].set_visible(False)
    a.tick_params(axis='y', length=0)
ax[0].set_yticks(range(6)); ax[0].set_yticklabels([l for _, l in LLM]); ax[0].set_ylim(5.55, -.55)
hd, lb = ax[0].get_legend_handles_labels(); fig.legend(hd, lb, loc='lower center', ncol=3, frameon=False)
fig.tight_layout(rect=(0, .07, 1, 1))
os.makedirs(os.path.join(SRC, 'figures'), exist_ok=True); b = os.path.join(SRC, 'figures', 'fig2_e1cf_full')
fig.savefig(b + '.png', dpi=600); fig.savefig(b + '.eps')
from PIL import Image
im = Image.open(b + '.png').convert('RGB'); im.save(b + '.tif', dpi=(600, 600), compression='tiff_lzw'); im.save(b + '.jpg', dpi=(600, 600), quality=95)
