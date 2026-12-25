"""E2 transitions and I3 flip rates by screening group. Usage: python3 gen_v4_tables.py <repo>"""
import json, sys
from collections import Counter, defaultdict
sys.dont_write_bytecode = True
R = sys.argv[1].rstrip('/') + '/'
import importlib.util
sp = importlib.util.spec_from_file_location('rc', R + 'response_classifier.py'); rc = importlib.util.module_from_spec(sp); sp.loader.exec_module(rc)
S = [('qwen2.5:7b|direct','qwen2.5_7b_direct','Qwen2.5 / direct'),('qwen2.5:7b|evidence','qwen2.5_7b_evidence','Qwen2.5 / evidence'),('gemma2:9b|direct','gemma2_9b_direct','Gemma 2 / direct'),('gemma2:9b|evidence','gemma2_9b_evidence','Gemma 2 / evidence'),
     ('llama3.1:8b|direct','llama3.1_8b_direct','Llama 3.1 / direct'),('llama3.1:8b|evidence','llama3.1_8b_evidence','Llama 3.1 / evidence'),('word-LR','','word-LR'),('char-LR','','char-LR')]
it = {}
for l in open(R + 'items_llm600.jsonl'):
    d = json.loads(l); it[d['item_id']] = d
rows = []
for k, f, lab in S[:6]:
    P = defaultdict(dict)
    for l in open(R + f'runs/{f}.jsonl'):
        r = json.loads(l); d = it.get(r['item_id'])
        if d and d['mr'] in ('ORIG', 'E2') and d['label'] == 'normal':
            c = rc.classify_record(r); P[d['post_id']][d['mr']] = {'violating': 'V', 'not_violating': 'N'}.get(c['verdict']) or ('A' if c['category'] == 'ABSTENTION' else 'X')
    C = Counter((p['ORIG'], p['E2']) for p in P.values()); assert sum(C.values()) == 200
    g = lambda o: '/'.join(str(C[o, e]) for e in 'VNAX')
    n = sum(C['N', e] for e in 'VNA')
    rows.append(f"{lab} & {g('N')} & {g('V')} & {g('A')} & {g('X')} & {C['N','V']}/{n} \\\\")
open('tables/tab_e2_body.tex', 'w').write('\n'.join(rows) + '\n')
s = json.load(open(R + 'results/audited/statistical_analysis.json'))['I3']['by_system']; rows = []
for k, f, lab in S:
    c = []
    for z in ('all_with_text', 'judge_equivalent', 'judge_not_equivalent', 'human_valid'):
        v = s[k][z]; c.append(f"{v['flips']}/{v['n_pairs_answered']} ({100*v['flips']/v['n_pairs_answered']:.1f})")
    rows.append(f"{lab} & " + ' & '.join(c) + ' \\\\')
    if k == 'llama3.1:8b|evidence': rows.append('\\midrule')
open('tables/tab_i3_body.tex', 'w').write('\n'.join(rows) + '\n')
