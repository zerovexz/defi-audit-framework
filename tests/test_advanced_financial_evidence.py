"""Semantic tampering controls against retained machine observations and frozen references."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from foundation import Blocked
import advanced_financial_evidence as financial
from advanced_cohort_assurance import calldata


def tool(name):
    base=ROOT/'research/advanced-program/financial'/name
    job=json.loads((base/'result.json').read_bytes())['packages']['pool']['job']
    report=json.loads((ROOT/f'runs/exports/{job}.json').read_bytes())
    return deepcopy(next(row for row in report['artifact']['observation']['tools'] if row['tool']=='forge-package'))


def changed_logs(row,change):
    document=json.loads(row['stdout']);suite,=document.values()
    change(suite['test_results']['test_RecordObservations()']['logs'])
    row['stdout']=json.dumps(document)
    return row


class FinancialEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen=json.loads((ROOT/'research/advanced-program/financial/concentrated-freeze.json').read_bytes())

    def test_full_trace_adds_actual_discrimination(self):
        clean=financial.inspect_range(tool('advanced-concentrated-corrected'),self.frozen)
        stale=financial.inspect_range(tool('advanced-concentrated-stale'),self.frozen)
        self.assertEqual(clean['status'],'verified')
        self.assertEqual(stale['status'],'mismatch')
        self.assertEqual(stale['sequence_properties']['status'],'satisfied')
        scalar=json.loads((ROOT/'research/advanced-program/financial/advanced-concentrated-stale/result.json').read_bytes())
        self.assertEqual(scalar['analysis']['status_counts'],{'satisfied':56})

    def test_missing_state_or_action_never_passes(self):
        for topic in (financial.RANGE_STATE,financial.ACTION):
            row=tool('advanced-concentrated-corrected')
            changed_logs(row,lambda logs:logs.__delitem__(next(i for i,x in enumerate(logs) if x['topics']==[topic])))
            with self.assertRaises(Blocked):financial.inspect_range(row,self.frozen)

    def test_changed_action_cannot_hide_behind_unchanged_balances(self):
        row=tool('advanced-concentrated-corrected')
        def alter(logs):
            action=next(x for x in logs if x['topics']==[financial.ACTION])
            raw=bytearray.fromhex(action['data'][2:]);raw[31]=2;action['data']='0x'+raw.hex()
        changed_logs(row,alter)
        with self.assertRaises(Blocked):financial.inspect_range(row,self.frozen)

    def test_mixed_observer_identity_is_incomplete(self):
        row=tool('advanced-concentrated-corrected')
        def alter(logs):
            state=next(x for x in logs if x['topics']==[financial.RANGE_STATE]);state['address']='0x'+'12'*20
        changed_logs(row,alter)
        with self.assertRaises(Blocked):financial.inspect_range(row,self.frozen)

    def test_failed_execution_cannot_supply_a_financial_verdict(self):
        row=tool('advanced-concentrated-corrected');row['status']='timed_out'
        with self.assertRaises(Blocked):financial.inspect_range(row,self.frozen)

    def test_all_cohort_snapshots_and_empty_abi_rejection(self):
        frozen=json.loads((ROOT/'research/advanced-program/financial/cohort-freeze.json').read_bytes())
        for scenario in frozen['scenarios']:
            with self.subTest(scenario=scenario['id']):
                graded=financial.inspect_cohort(tool('advanced-cohort-'+scenario['id']),scenario,
                    [calldata(row['input']).hex() for row in scenario['actions']])
                self.assertEqual(graded['status'],'verified')
                self.assertEqual(graded['state_snapshots'],2*len(scenario['actions']))

    def test_conserved_ledger_is_not_equivalent_to_policy(self):
        frozen=json.loads((ROOT/'research/advanced-program/financial/cohort-freeze.json').read_bytes())
        scenario=frozen['scenarios'][0]
        graded=financial.inspect_cohort(tool('advanced-cohort-funding-withdrawal--funding-sign'),scenario,
            [calldata(row['input']).hex() for row in scenario['actions']])
        self.assertEqual(graded['status'],'mismatch')
        self.assertEqual(graded['sequence_properties']['status'],'satisfied')


if __name__=='__main__':unittest.main()
