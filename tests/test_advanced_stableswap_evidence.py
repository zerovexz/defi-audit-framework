"""Independent root-certificate and missing-observation controls for stable-pool evidence."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from advanced_stableswap_evidence import STATE, certificates, inspect, polynomial, positive_root_ceiling
from advanced_stable_assurance import calldata
from foundation import Blocked


class StableEvidence(unittest.TestCase):
    def setUp(self):
        self.frozen = json.loads((ROOT / 'research/advanced-program/stableswap/freeze.json').read_bytes())
        report = json.loads((ROOT / 'runs/exports/d5f419ffec8d4662914d8b27caf55273.json').read_bytes())
        self.forge = deepcopy(next(row for row in report['artifact']['observation']['tools'] if row['tool'] == 'forge-package'))
        self.document = json.loads(self.forge['stdout'])
        suite, = self.document.values()
        self.events = suite['test_results']['test_RecordObservations()']['logs']
        self.inputs = [calldata(row['input']).hex() for row in self.frozen['actions']]

    def grade(self):
        self.forge['stdout'] = json.dumps(self.document)
        return inspect(self.forge, self.frozen, self.inputs)

    def test_root_certificates_and_actual_full_state_agree(self):
        self.assertEqual(certificates(self.frozen)['certificates'], 56)
        self.assertEqual(self.grade()['status'], 'verified')

    def test_quadratic_formula_checks_each_proposed_swap_without_bisection(self):
        for row in self.frozen['actions']:
            for c in row['certificates']:
                if c['kind'] != 'z':
                    continue
                z = positive_root_ceiling(c['d'], c['input_reserve'])
                self.assertEqual(z, c['z'])
                self.assertGreater(polynomial(c['d'], c['input_reserve'], z-1), 0)
                self.assertLessEqual(polynomial(c['d'], c['input_reserve'], z), 0)

    def test_corrupt_root_and_certificate_residuals_are_rejected(self):
        original = deepcopy(self.frozen)
        for key in ('d', 'p_d', 'p_next'):
            self.frozen = deepcopy(original)
            c = next(c for row in self.frozen['actions'] for c in row['certificates'] if c['kind'] == 'D')
            c[key] += 1
            with self.subTest(key=key), self.assertRaises(Blocked):
                certificates(self.frozen)
        self.frozen = deepcopy(original)
        c = next(c for row in self.frozen['actions'] for c in row['certificates'] if c['kind'] == 'z')
        c['z'] -= 1
        with self.assertRaises(Blocked):
            certificates(self.frozen)

    def test_missing_or_duplicate_observations_do_not_pass(self):
        index = next(i for i, row in enumerate(self.events) if row['topics'] == [STATE])
        event = self.events.pop(index)
        with self.assertRaises(Blocked):
            self.grade()
        self.events.insert(index, event)
        self.events.insert(index, event)
        with self.assertRaises(Blocked):
            self.grade()

    def test_changed_expected_calldata_is_detected(self):
        self.inputs[2] = '00' + self.inputs[2][2:]
        result = self.grade()
        self.assertEqual(result['status'], 'mismatch')
        self.assertTrue(any(row['field'] == 'input' for row in result['differences']))

    def test_conserved_final_fee_credit_cannot_substitute_another_lp(self):
        last = next(row for row in reversed(self.events) if row['topics'] == [STATE])
        data = bytearray.fromhex(last['data'][2:])
        a, b = (4+10)*32, (4+12)*32
        data[a:a+32] = (4).to_bytes(32, 'big')
        data[b:b+32] = (0).to_bytes(32, 'big')
        last['data'] = '0x' + data.hex()
        result = self.grade()
        self.assertEqual(result['status'], 'mismatch')


if __name__ == '__main__':
    unittest.main()
