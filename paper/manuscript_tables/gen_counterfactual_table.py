"""Two main counterfactual tables: H1 with an abstention counted as not flagged (tab_cfmain_body.tex), and the outcome of
   the lost flags with H1 on pairs with two valid verdicts, LLM conditions only (tab_cfvalid_body.tex).
   python3 paper/manuscript_tables/gen_counterfactual_table.py . [out_dir]"""
import json, sys
from pathlib import Path
R = Path(sys.argv[1]); OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent / 'tables'; D = R / 'results' / 'e1_counterfactual_full'
A = json.load(open(D / 'analysis.json'))['systems']; S6 = json.load(open(D / 'extras.json'))['S6_valid_only']
NAMES = [('Qwen2.5 / direct', 'qwen2.5:7b|direct'), ('Qwen2.5 / evidence', 'qwen2.5:7b|evidence'), ('Gemma 2 / direct', 'gemma2:9b|direct'), ('Gemma 2 / evidence', 'gemma2:9b|evidence'), None,
         ('Llama 3.1 / direct', 'llama3.1:8b|direct'), ('Llama 3.1 / evidence', 'llama3.1:8b|evidence'), None, ('word-LR', 'word-LR'), ('char-LR', 'char-LR')]
sg = lambda v: f"{v:+.1f}".replace('-', '$-$') if round(v, 1) else '0.0'
def exact(v, n):                    # the JSON files store four decimals; go back to k/n so that a value is rounded only once
    k = round(v * n); return k / n if abs(k / n - v) <= 6e-5 else v
def pct(b, c, n): return 100 * (b - c) / n
def p(v): return '--' if v is None else '$<$0.001' if v < .001 else f'{v:.3f}'
def ci(x): return '[' + ', '.join(sg(100 * exact(v, x['n_pairs'])) for v in x['rd_ci95_post_bootstrap']) + ']'
def holm(x, *keys): return next((x[k] for k in keys if k in x), None)
rows, valid = [], []
for item in NAMES:
    if item is None:
        for t in (rows, valid): t.append('\\midrule')
        continue
    name, key = item; h = A[key]['H1_PLC_minus_NEU']; hp = [k for k in h if k.startswith('holm')]
    e = S6.get(key); lost = e['lost_flags_PLC_to_NEU'] if e else {'to_not_violating': h['b_only_x'], 'to_insufficient': 0}; NV, INS = lost.get('to_not_violating', 0), lost.get('to_insufficient', 0); v = e['valid_only_H1'] if e else None
    assert NV + INS == h['b_only_x'], (key, lost)
    rd = lambda x: f"{sg(pct(x['b_only_x'], x['c_only_y'], x['n_pairs']))} {ci(x)}"
    rows.append(' & '.join([name, str(h['n_pairs']), f"{100*exact(h['rate_x'], h['n_pairs']):.1f}", f"{100*exact(h['rate_y'], h['n_pairs']):.1f}", rd(h),
        f"{h['b_only_x']}/{h['c_only_y']}", p(holm(h, *hp))]) + ' \\\\')
    if v: valid.append(' & '.join([name, str(NV), str(INS), str(v['n_pairs']), rd(v), f"{v['b_only_x']}/{v['c_only_y']}", p(holm(v, 'holm_p_4_conditions'))]) + ' \\\\')
while valid[-1] == '\\midrule': valid.pop()
for f, t in (('tab_cfmain_body', rows), ('tab_cfvalid_body', valid)): (OUT / f'{f}.tex').write_text('\n'.join(t) + '\n'); print('\n'.join(t))
