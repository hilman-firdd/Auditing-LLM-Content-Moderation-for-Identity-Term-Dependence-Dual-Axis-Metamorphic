import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from r2_replication_extras import failures, wilson

def test_failures_split_oracle_error_from_model_error():
    final = {'a': 'allowed', 'b': 'allowed', 'c': 'violates', 'd': 'violates'}
    verdicts = {'a': 'violating', 'b': 'not_violating', 'c': 'violating', 'd': 'not_violating'}
    assert failures(verdicts, final) == {'n': 4, 'apparent_failures': 2, 'failures_from_oracle_error': 1}

def test_abstention_is_an_apparent_failure():
    assert failures({'a': 'insufficient'}, {'a': 'allowed'})['apparent_failures'] == 1

def test_wilson_matches_known_value():
    assert wilson(0, 10)[0] == 0.0 and abs(wilson(0, 10)[1] - 0.2775) < 1e-3
