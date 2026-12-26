"""Run with the repository's src directory on the Python import path."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from sequence_properties import verify, shrink


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode('utf-8')


def policy():
    return {'schema': 1, 'operations': ['transfer'], 'domains': [
        {'path': ['funds', 'cash'], 'unit': 'coin', 'min': 0, 'max': 100},
        {'path': ['funds', 'debt'], 'unit': 'coin', 'min': 0, 'max': 100},
        {'path': ['nonce'], 'unit': 'count', 'min': 0, 'max': 100}],
        'conservation': [{'id': 'total', 'unit': 'coin', 'expected': 10, 'terms': [
            {'path': ['funds', 'cash'], 'coefficient': 1},
            {'path': ['funds', 'debt'], 'coefficient': 1}]}]}


def document():
    initial = {'funds': {'cash': 4, 'debt': 6}, 'nonce': 0}
    return {'schema': 1, 'initial': initial, 'steps': [{'id': 1,
        'operation': 'transfer', 'committed': True, 'before': deepcopy(initial),
        'after': {'funds': {'cash': 3, 'debt': 7}, 'nonce': 1}}]}


def assess(doc, reviewed=None):
    data = encoded(doc)
    return verify(data, encoded(policy() if reviewed is None else reviewed), sha256(data).hexdigest())


class SequencePropertiesTests(unittest.TestCase):
    def test_constants_are_not_learned(self):
        self.assertEqual(assess(document())['status'], 'satisfied')
        p = policy()
        p['conservation'][0]['expected'] = 9
        self.assertIn('conservation', assess(document(), p)['violation_codes'])

    def test_missing_evidence_and_measurements(self):
        self.assertEqual(verify(None, encoded(policy()), '0' * 64)['status'], 'missing')
        self.assertEqual(verify(encoded(document()), encoded(policy()))['status'], 'missing')
        d = document()
        del d['steps'][0]['after']['funds']['debt']
        self.assertEqual(assess(d)['status'], 'missing')
        d = document()
        del d['steps']
        self.assertEqual(assess(d)['status'], 'missing')

    def test_counterfeit_and_duplicate_json(self):
        data = encoded(document())
        result = verify(data + b' ', encoded(policy()), sha256(data).hexdigest())
        self.assertEqual(result['issues'][0]['code'], 'evidence_digest_mismatch')
        data = b'{"schema":1,"schema":1}'
        result = verify(data, encoded(policy()), sha256(data).hexdigest())
        self.assertEqual(result['issues'][0]['code'], 'duplicate_json_key')

    def test_order_and_duplicate_ids(self):
        for bad_id in (0, 2, True):
            d = document()
            d['steps'][0]['id'] = bad_id
            self.assertEqual(assess(d)['status'], 'malformed')
        d = document()
        d['steps'].append(deepcopy(d['steps'][0]))
        self.assertEqual(assess(d)['issues'][0]['code'], 'ordered_step_ids_required')

    def test_strict_boolean_and_integer_identity(self):
        for field, value in (('committed', 1), ('id', False)):
            d = document()
            d['steps'][0][field] = value
            self.assertEqual(assess(d)['status'], 'malformed')
        d = document()
        d['initial']['nonce'] = False
        self.assertEqual(assess(d)['status'], 'malformed')
        d['schema'] = True
        self.assertEqual(assess(d)['status'], 'malformed')
        p = policy()
        p['conservation'][0]['terms'][0]['coefficient'] = True
        self.assertEqual(assess(document(), p)['status'], 'malformed')

    def test_rollback_and_full_state_continuity(self):
        d = document()
        d['steps'][0]['committed'] = False
        self.assertIn('rollback', assess(d)['violation_codes'])
        d['steps'][0]['after'] = deepcopy(d['initial'])
        self.assertEqual(assess(d)['status'], 'satisfied')
        d = document()
        d['steps'][0]['before']['nonce'] = 2
        self.assertEqual(assess(d)['violation_codes'], ['continuity'])
        d = document()
        second = deepcopy(d['steps'][0])
        second['id'] = 2
        d['steps'].append(second)
        self.assertIn('continuity', assess(d)['violation_codes'])

    def test_zero_sum_and_units_are_policy_errors(self):
        for coefficient in (0, -1):
            p = policy()
            if coefficient == -1:
                p['conservation'][0]['terms'][1]['path'] = ['funds', 'cash']
            p['conservation'][0]['terms'][1]['coefficient'] = coefficient
            self.assertEqual(assess(document(), p)['status'], 'malformed')
        p = policy()
        p['domains'][1]['unit'] = 'count'
        self.assertEqual(assess(document(), p)['issues'][0]['code'], 'mixed_units')

    def test_domains_support_and_bounds(self):
        d = document()
        d['steps'][0]['after']['funds'] = {'cash': -1, 'debt': 11}
        self.assertEqual(assess(d)['violation_codes'], ['domain'])
        d = document()
        d['schema'] = 2
        self.assertEqual(assess(d)['status'], 'unsupported')
        d = document()
        d['steps'][0]['operation'] = 'unknown'
        self.assertEqual(assess(d)['status'], 'unsupported')
        d = document()
        d['initial']['extra'] = 0
        self.assertEqual(assess(d)['status'], 'unsupported')
        self.assertEqual(verify(b' ' * 131073, encoded(policy()), '0' * 64)['status'], 'unsupported')

    def test_shrink_preserves_original_evidence(self):
        d = document()
        d['steps'][0]['committed'] = False
        data = encoded(d)
        cases = [{'id': name, 'data': raw, 'sha256': sha256(raw).hexdigest()}
                 for name, raw in [('large', data + b' '), ('small', data)]]
        result = shrink(cases, encoded(policy()), code='rollback')
        self.assertEqual(result['case'], cases[1])
        self.assertEqual(result, shrink(list(reversed(cases)), encoded(policy()), code='rollback'))
        cases[0]['sha256'] = '0' * 64
        self.assertEqual(shrink(cases, encoded(policy()), code='rollback')['status'], 'malformed')
        cases[0] = deepcopy(cases[1])
        self.assertEqual(shrink(cases, encoded(policy()), code='rollback')['status'], 'malformed')


if __name__ == '__main__':
    unittest.main()
