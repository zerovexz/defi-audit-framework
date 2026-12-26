"""Detect altered original transitions independently of scalar flags or cached summaries."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src')]
from ethereum_hash import keccak
from foundation import Blocked
import weighted_transition_evidence as evidence


class WeightedTransitionTests(unittest.TestCase):
    def setUp(self):
        report=json.loads((ROOT/'runs/exports/42daa196892d4e8282fa6bfd5dbd1af7.json').read_bytes())
        self.tool=next(row for row in report['artifact']['observation']['tools'] if row['tool']=='forge-package')

    def mutate(self,topic,change):
        document=json.loads(self.tool['stdout'])
        logs=next(iter(document.values()))['test_results']['test_RecordObservations()']['logs']
        change(logs,next(log for log in logs if log['topics']==[topic]))
        self.tool['stdout']=json.dumps(document)

    def test_known_ethereum_hash_and_selector(self):
        self.assertEqual(keccak(b'').hex(),'c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470')
        self.assertEqual(keccak(b'transfer(address,uint256)')[:4].hex(),'a9059cbb')

    def test_original_raw_transitions_match_separate_reference(self):
        result=evidence.inspect(ROOT,self.tool)
        self.assertEqual((result['status'],result['transitions'],result['state_snapshots'],result['rational_reconciliations']),
            ('verified',16,33,34))

    def test_missing_or_duplicate_full_state_blocks(self):
        for duplicate in (False,True):
            self.setUp()
            self.mutate(evidence.STATE,lambda logs,row:logs.append(deepcopy(row)) if duplicate else logs.remove(row))
            with self.subTest(duplicate=duplicate),self.assertRaises(Blocked):
                evidence.inspect(ROOT,self.tool)

    def test_changed_packed_balance_detected_even_with_scalar_flags_unchanged(self):
        def change(logs,row):
            raw=bytearray.fromhex(row['data'][2:])
            # Dynamic bytes start at byte128; value0 starts at128+161.
            raw[128+161+7]^=1
            row['data']='0x'+raw.hex()
        self.mutate(evidence.STATE,change)
        self.assertEqual(evidence.inspect(ROOT,self.tool)['status'],'mismatch')

    def test_rational_liability_or_denominator_is_not_trusted(self):
        def change(logs,row):
            raw=bytearray.fromhex(row['data'][2:])
            raw[128+5*32+31]^=1
            row['data']='0x'+raw.hex()
        self.mutate(evidence.AUDIT,change)
        self.assertEqual(evidence.inspect(ROOT,self.tool)['status'],'mismatch')

    def test_caller_and_calldata_bind_the_operation(self):
        def change(logs,row):
            raw=bytearray.fromhex(row['data'][2:]);raw[63]^=1
            row['data']='0x'+raw.hex()
        self.mutate(evidence.ACTION,change)
        self.assertEqual(evidence.inspect(ROOT,self.tool)['status'],'mismatch')


if __name__=='__main__':
    unittest.main()
