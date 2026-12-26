"""Exercise semantic corruption of real loaded-SBF transcripts, independent of file hashes."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from foundation import Blocked
import sbf_evidence


class SBFEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        report=json.loads((ROOT/'runs/advanced-sbf/9648094784a44ba2aaee9085582cab41/stdout.json').read_bytes())
        cls.rows=[json.loads(line) for line in report['stdout'].splitlines()]
        cls.frozen=json.loads((ROOT/'research/advanced-program/solana/sbf-expectations.json').read_bytes())

    def grade(self,rows):return sbf_evidence.grade(''.join(json.dumps(row)+'\n' for row in rows),self.frozen)

    def test_loaded_elf_measurements_are_not_native_costs(self):
        grade=self.grade(self.rows)
        self.assertEqual((grade['status'],grade['matched_cases']),('verified',29))
        normal=next(row for row in grade['compute_observations'] if row['id']=='normal')
        self.assertNotEqual(normal['execution'],500)

    def test_simulation_must_not_persist(self):
        rows=deepcopy(self.rows);rows[0]['after_simulation'][3]['data']='00'*48
        self.assertEqual(self.grade(rows)['status'],'mismatch')

    def test_boolean_compute_and_disagreement_are_rejected(self):
        for value in (True,0,1_400_001):
            rows=deepcopy(self.rows);rows[0]['result']['compute_units']=value
            self.assertEqual(self.grade(rows)['status'],'mismatch')

    def test_missing_duplicate_cases_never_become_success(self):
        with self.assertRaises(Blocked):self.grade(self.rows[:-1])
        rows=deepcopy(self.rows);rows[-1]=rows[0]
        with self.assertRaises(Blocked):self.grade(rows)

    def test_rejection_cannot_keep_part_of_first_instruction(self):
        rows=deepcopy(self.rows);row=next(row for row in rows if row['id']=='rollback-second')
        row['after'][3]['data']=row['after'][3]['data'][:-16]+(83).to_bytes(8,'little').hex()
        self.assertEqual(self.grade(rows)['status'],'mismatch')

    def test_setup_rejection_is_not_counted_as_execution(self):
        rows=deepcopy(self.rows);row=next(row for row in rows if row['id']=='executable')
        row['setup']['status']='committed'
        self.assertEqual(self.grade(rows)['status'],'mismatch')


if __name__=='__main__':unittest.main()
