"""Semantic tampering controls for independently graded educational native-SVM evidence."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'),str(ROOT / 'tools')]
from foundation import Blocked
import solana_native
import solana_native_evidence as evidence

PIN = 'cd48b174ac840e3a2fee50a2da79ea9c8e13590819b0fa0c8f1b5d4f66057046'
RECEIPT = ROOT / f'runs/solana-native/{PIN}/30314a5f05b04963aeae6db597a28c58/stdout.json'


class NativeAssuranceTests(unittest.TestCase):
    def setUp(self):
        self.report = json.loads(RECEIPT.read_bytes())

    def grade(self):
        return evidence.grade(ROOT,self.report,'assessments/solana-ledger',PIN)

    def alter(self,identity,fn):
        rows = [json.loads(line) for line in self.report['stdout'].splitlines()]
        fn(next(row for row in rows if row['id']==identity))
        self.report['stdout']='\n'.join(json.dumps(row) for row in rows)+'\n'

    def test_original_exact_data_fee_and_rollback(self):
        result = self.grade()
        self.assertEqual((result['status'],result['transaction_cases'],result['setup_rejection_cases']),('verified',27,2))

    def test_changed_original_state_or_alias_is_not_accepted(self):
        self.alter('normal',lambda row:row['before'][3].update(owner='00'*32))
        self.assertEqual(self.grade()['status'],'mismatch')

    def test_simulation_persistence_is_detected(self):
        self.alter('normal',lambda row:row['after_simulation'][3].update(data=row['after'][3]['data']))
        self.assertEqual(self.grade()['status'],'mismatch')

    def test_failed_second_instruction_must_restore_complete_ledger(self):
        self.alter('rollback-second',lambda row:row['after'][3].update(data=row['after'][3]['data'][:80]+'5300000000000000'))
        self.assertEqual(self.grade()['status'],'mismatch')

    def test_bool_cannot_impersonate_error_index(self):
        self.alter('rollback-second',lambda row:row['result'].update(index=True))
        self.assertEqual(self.grade()['status'],'mismatch')

    def test_duplicate_or_missing_case_is_not_accepted(self):
        self.report['stdout'] += self.report['stdout'].splitlines()[0]+'\n'
        with self.assertRaisesRegex(Blocked,'case_set'):
            self.grade()

    def test_build_and_containment_are_independent_of_raw_states(self):
        self.report['containment']['egress_denied']=1
        with self.assertRaisesRegex(Blocked,'receipt_mismatch'):
            self.grade()
        self.report=json.loads(RECEIPT.read_bytes())
        self.report['build']['binary_sha256']='0'*64
        with self.assertRaisesRegex(Blocked,'binary_mismatch'):
            self.grade()

    def test_observed_source_control_does_not_pass_as_clean(self):
        pin='3621268a7ace4660d9cd4d3f989c5234376756120af72b8e22b0300be535ee23'
        path=ROOT/f'runs/solana-native/{pin}/341656d613f04d02b0ce9b0b3374a3ba/stdout.json'
        result=evidence.grade(ROOT,json.loads(path.read_bytes()),'assessments/solana-ledger-no-signer',pin)
        self.assertEqual(result['status'],'mismatch')
        self.assertEqual({row['case'] for row in result['differences']},{'missing-signer'})

    def test_width_and_unknown_case_modes_block_before_execution(self):
        for mode,amount in [('unimplemented',17),('normal',True),('normal',2**64)]:
            with self.subTest(mode=mode,amount=amount),self.assertRaises(Blocked):
                solana_native.read_cases(json.dumps({'schema':1,'cases':[{'id':'one','mode':mode,'balances':[100,0],'amounts':[amount]}]}))

    def test_unhashable_mode_and_nonfinite_json_are_controlled_rejections(self):
        for mode in ([],{},None,True):
            with self.subTest(mode=mode),self.assertRaises(Blocked):
                solana_native.read_cases(json.dumps({'schema':1,'cases':[{'id':'one','mode':mode,'balances':[100,0],'amounts':[17]}]}))
        with self.assertRaises(Blocked):
            solana_native.parse_json('{"x":NaN}')

    def test_boolean_schema_and_missing_snapshot_are_rejected(self):
        self.report['schema']=True
        with self.assertRaisesRegex(Blocked,'receipt_mismatch'):
            self.grade()
        self.report=json.loads(RECEIPT.read_bytes())
        self.alter('normal',lambda row:row.pop('after'))
        self.assertEqual(self.grade()['status'],'mismatch')

    def test_unreviewed_self_consistent_source_manifest_is_not_admission(self):
        request=json.loads((ROOT/'assessments/solana-ledger/solana-native.json').read_bytes())
        request['files']['processor.rs']='0'*64
        raw=json.dumps(request).encode()
        actual_read=solana_native.bounded_read
        def read(path,limit):
            return raw if path.name==solana_native.MANIFEST else actual_read(path,limit)
        with patch.object(solana_native,'bounded_read',side_effect=read),self.assertRaisesRegex(Blocked,'source_not_reviewed'):
            solana_native.approve(ROOT,'assessments/solana-ledger',sha256(raw).hexdigest())


if __name__ == '__main__':
    unittest.main()
