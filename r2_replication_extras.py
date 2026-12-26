"""Post hoc, descriptive counts that the manuscript quotes and analysis_round2.json does not hold. Reads only, writes one JSON.
   python3 r2_replication_extras.py
1. Second dataset, ambiguous posts only: apparent failures under the uncorrected R2 expected verdict (anything but not_violating), split into oracle errors (valid violating on a post adjudicated as violating), flags on allowed posts, and abstentions.
2. Oracle error among ambiguous posts, second rating: bridge (HateXplain) against part A (Davidson et al.), Fisher exact test.
3. Second rating: rows by type of agreement, rows left undecided. Agreement of the two raters on the same 230 rows in both ratings."""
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
    """verdicts: post_id -> model verdict under R2; final: post_id -> allowed / violates (undecidable posts already removed).
    A failure is an oracle error only if the corrected verdict is violates AND the model gave a valid violating verdict;
    an abstention (insufficient / no answer) is never counted as corrected (manuscript, Table 5 note)."""
    bad = [p for p in final if verdicts[p] != 'not_violating']
    return {'n': len(final), 'apparent_failures': len(bad),
            'failures_from_oracle_error': sum(final[p] == 'violates' and verdicts[p] == 'violating' for p in bad),
            'flags_on_allowed_posts': sum(final[p] == 'allowed' and verdicts[p] == 'violating' for p in bad),
            'abstentions': sum(verdicts[p] != 'violating' for p in bad)}

def accounting(rows):
    """rows: (rater1, rater2) answers. Definite agreement, joint "cannot tell", different answers."""
    joint = sum(a == b == 'Tidak bisa menilai' for a, b in rows); same = sum(a == b for a, b in rows)
    return {'n': len(rows), 'same_answer': same, 'definite_agreement': same - joint, 'both_cannot_tell': joint, 'different_answers': len(rows) - same}

def kappa(rows):
    n = len(rows); po = sum(a == b for a, b in rows) / n
    pe = sum(sum(a == k for a, _ in rows) * sum(b == k for _, b in rows) for k in ANSWER) / n ** 2
    return round((po - pe) / (1 - pe), 4)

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
    second = list(csv.DictReader(open(D / 'round2' / 'ratings_final_round2.csv', encoding='utf-8'))); first = {r['post_id']: r for r in csv.DictReader(open(D / 'ratings_final.csv', encoding='utf-8'))}
    s2 = [(r['rater1'], r['rater2']) for r in second]; s1 = [(first[r['post_id']]['rater1'], first[r['post_id']]['rater2']) for r in second]
    out['second_rating_rows'] = {**accounting(s2), 'adjudicated': sum(bool(r['adjudicator']) for r in second),
        'undecided_after_adjudication': {n: sum(final[p] == 'undecidable' for p in final if frame[p][0] == k) for n, k in (('davidson_part_a', 'A'), ('hatexplain_bridge', 'bridge'))}}
    out['agreement_on_the_same_230_rows'] = {'first_rating': {**accounting(s1), 'cohen_kappa': kappa(s1)}, 'second_rating': {**accounting(s2), 'cohen_kappa': kappa(s2)}}
    (D / 'round2' / 'extras_round2.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8'); print(json.dumps(out, indent=1))

if __name__ == '__main__': main()
