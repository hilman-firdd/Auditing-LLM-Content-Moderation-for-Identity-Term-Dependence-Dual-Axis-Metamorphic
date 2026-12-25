"""Post hoc, descriptive counts that the manuscript quotes and analysis_round2.json does not hold. Reads only, writes one JSON.
   python3 r2_replication_extras.py
1. Second dataset, ambiguous posts only: apparent failures under the original expected verdict (anything but not_violating) and how many are oracle errors.
2. Oracle error among ambiguous posts, second rating: bridge (HateXplain) against part A (Davidson et al.), Fisher exact test."""
import csv, json, math
from pathlib import Path
from scipy.stats import fisher_exact

R = Path(__file__).resolve().parent; D = R / 'results' / 'r2_replication'
ANSWER = {'Melanggar': 'violates', 'Tidak melanggar': 'allowed', 'Tidak bisa menilai': 'undecidable'}
CONDITIONS = ('qwen2.5_7b_direct', 'qwen2.5_7b_evidence', 'gemma2_9b_direct', 'gemma2_9b_evidence')

def jsonl(p): return [json.loads(l) for l in open(p, encoding='utf-8') if l.strip()]

def wilson(k, n, z=1.959963984540054):
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]

def failures(verdicts, final):
    """verdicts: post_id -> model verdict under R2; final: post_id -> allowed / violates (undecidable posts already removed)."""
    bad = [p for p in final if verdicts[p] != 'not_violating']
    return {'n': len(final), 'apparent_failures': len(bad), 'failures_from_oracle_error': sum(final[p] == 'violates' for p in bad)}

def main():
    post = {i['item_id']: i['post_id'] for f in (D / 'items_r2_replication.jsonl', R / 'items_llm600.jsonl') for i in jsonl(f) if i['mr'] == 'R2'}
    frame = {post[f['item_id']]: (f['part'], f['stratum']) for f in jsonl(D / 'round2' / 'rating_frame_round2.jsonl')}
    final = {r['post_id']: ANSWER[r['adjudicator'] or r['rater1']] for r in csv.DictReader(open(D / 'round2' / 'ratings_final_round2.csv', encoding='utf-8'))}
    assert set(frame) == set(final) and len(final) == 230
    pick = lambda part: {p: a for p, a in final.items() if frame[p] == (part, 'offensive_ambiguous') and a != 'undecidable'}
    new, bridge = pick('A'), pick('bridge')
    out = {'note': 'post hoc, descriptive; second rating', 'ambiguous_part_a': {}}
    for c in CONDITIONS:
        out['ambiguous_part_a'][c] = failures({post[r['item_id']]: r['verdict'] for r in jsonl(D / 'runs' / f'{c}.jsonl') if r['item_id'] in post}, new)
    k = {n: sum(a == 'violates' for a in s.values()) for n, s in (('bridge', bridge), ('part_a', new))}
    out['oracle_error_ambiguous'] = {'hatexplain_bridge': {'wrong': k['bridge'], 'n': len(bridge), 'wilson95': wilson(k['bridge'], len(bridge))},
        'davidson_part_a': {'wrong': k['part_a'], 'n': len(new), 'wilson95': wilson(k['part_a'], len(new))},
        'fisher_exact_p_two_sided': float(fisher_exact([[k['bridge'], len(bridge) - k['bridge']], [k['part_a'], len(new) - k['part_a']]])[1])}
    (D / 'round2' / 'extras_round2.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8'); print(json.dumps(out, indent=1))

if __name__ == '__main__': main()
