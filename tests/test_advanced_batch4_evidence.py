"""Tampering tests use original isolated observations, never fabricated successful execution."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'), str(ROOT/'tools')]
from foundation import Blocked
import advanced_durable_assurance as durable
import advanced_sbf_cpi as cpi
import stable_entitlement_evidence as stable
import advanced_stable_assurance


class DurableEvidence(unittest.TestCase):
    def setUp(self):
        marker = json.loads((durable.BASE/'latest.json').read_bytes())
        self.observation = json.loads((ROOT/marker['stdout']['path']).read_bytes())
        self.approval, _ = durable.approval()

    def test_original_crash_recovery_observations(self):
        self.assertEqual(durable.grade(self.observation, self.approval)['status'], 'verified')

    def test_missing_step_or_changed_boundary_cannot_pass(self):
        changed = deepcopy(self.observation)
        changed['observations'].pop()
        with self.assertRaises(Blocked):
            durable.grade(changed, self.approval)
        self.observation['observations'][0]['first']['exit_code'] = 72
        self.assertEqual(durable.grade(self.observation, self.approval)['status'], 'mismatch')

    def test_duplicate_journal_and_wrong_recipient_are_detected(self):
        row = self.observation['observations'][14]['after']
        value = json.loads(row['stdout'])
        value['state']['released'] = [0,30]
        row['stdout'] = json.dumps(value)
        self.assertEqual(durable.grade(self.observation, self.approval)['status'], 'mismatch')

    def test_failed_containment_does_not_become_a_verdict(self):
        self.observation['containment']['egress_denied'] = False
        with self.assertRaises(Blocked):
            durable.grade(self.observation, self.approval)


class CpiEvidence(unittest.TestCase):
    def setUp(self):
        marker = json.loads((cpi.BASE/'latest.json').read_bytes())
        self.outer = json.loads((ROOT/marker['stdout']['path']).read_bytes())
        self.rows = [json.loads(line) for line in self.outer['stdout'].splitlines()]

    def grade(self):
        return cpi.grade(''.join(json.dumps(row)+'\n' for row in self.rows))

    def test_actual_loaded_programs_and_independent_pda(self):
        self.assertEqual(self.grade()['status'], 'verified')
        address, bump = cpi.pda()
        self.assertTrue(all(row['pda'] == address and row['bump'] == bump for row in self.rows))

    def test_privilege_rejection_changed_to_commit_is_detected(self):
        self.rows[4]['result']['status'] = 'committed'
        self.assertEqual(self.grade()['status'], 'mismatch')

    def test_aggregate_preserving_wrong_user_state_is_detected(self):
        self.rows[0]['after'][3]['data'], self.rows[0]['after'][4]['data'] = self.rows[0]['after'][4]['data'], self.rows[0]['after'][3]['data']
        self.assertEqual(self.grade()['status'], 'mismatch')

    def test_bool_compute_and_missing_cpi_log_are_detected(self):
        self.rows[0]['result']['compute_units'] = True
        self.rows[0]['result']['logs'] = []
        self.assertEqual(self.grade()['status'], 'mismatch')

    def test_missing_case_and_failed_recovery_are_not_success(self):
        removed = self.rows.pop()
        with self.assertRaises(Blocked): self.grade()
        self.rows.append(removed)
        self.rows[3]['recovery']['result']['status'] = 'rejected'
        self.assertEqual(self.grade()['status'], 'mismatch')


class StableAllowanceEvidence(unittest.TestCase):
    def setUp(self):
        self.original = advanced_stable_assurance.load_frozen()
        self.frozen = json.loads((ROOT/'research/advanced-program/stableswap/entitlements/freeze.json').read_bytes())
        self.inputs = [advanced_stable_assurance.calldata(row['input']).hex() for row in self.original['actions']]
        self.report = json.loads((ROOT/'runs/exports/46dcfa7402684fd98fb89d6d6eea383e.json').read_bytes())
        self.tool = next(row for row in self.report['artifact']['observation']['tools'] if row['tool']=='forge-package')
        self.document = json.loads(self.tool['stdout'])
        suite, = self.document.values()
        self.events = suite['test_results']['test_RecordObservations()']['logs']

    def grade(self):
        tool = dict(self.tool, stdout=json.dumps(self.document))
        return stable.inspect(tool, self.original, self.frozen, self.inputs)

    def test_original_allowances_and_second_pull_rollback(self):
        self.assertEqual(self.grade()['status'], 'verified')

    def test_missing_or_substituted_allowance_observer_is_rejected(self):
        event = next(row for row in self.events if row['topics']==[stable.ALLOWANCES])
        event['address'] = '0x'+'ab'*20
        with self.assertRaises(Blocked): self.grade()

    def test_changed_allowance_and_noncanonical_rollback_are_detected(self):
        event = next(row for row in self.events if row['topics']==[stable.ALLOWANCES])
        data = bytearray.fromhex(event['data'][2:]);data[-1] ^= 1
        event['data'] = '0x'+data.hex()
        self.assertEqual(self.grade()['allowance_status'], 'mismatch')
        probe = next(row for row in self.events if row['topics']==[stable.ROLLBACK])
        probe['data'] += '00'*32
        with self.assertRaises(Blocked): self.grade()


if __name__ == '__main__':
    unittest.main()
