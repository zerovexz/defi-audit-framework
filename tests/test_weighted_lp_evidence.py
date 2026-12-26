"""Keep weighted coverage conditional on reviews, every source control and original raw evidence."""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src')]
from foundation import Blocked
import reviewed_candidates
import weighted_lp_evidence as consumer
import weighted_transition_evidence


def write_json(path,value):
    raw=json.dumps(value,sort_keys=True).encode()
    path.write_bytes(raw)
    return sha256(raw).hexdigest()


@contextmanager
def copied(paths):
    with TemporaryDirectory(prefix='weighted-consumer-',dir=ROOT/'runs') as directory:
        root=Path(directory)
        for path in paths:
            destination=root/path
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(ROOT/path,destination)
        yield root


@contextmanager
def review_copy(binding):
    packet=json.loads((ROOT/binding['packet']['path']).read_bytes())
    paths={binding[key]['path'] for key in ('packet','receipt','response')}|set(packet['files'])
    with copied(paths) as root:yield root,deepcopy(binding)


def replace_response(root,binding,response):
    binding['response']['sha256']=write_json(root/binding['response']['path'],response)
    path=root/binding['receipt']['path']
    receipt=json.loads(path.read_bytes())
    receipt['response_sha256']=binding['response']['sha256']
    binding['receipt']['sha256']=write_json(path,receipt)


class WeightedCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index=json.loads((ROOT/consumer.INDEX).read_bytes())
        cls.bindings=cls.index['runtime']
        cls.reports={row['job']:json.loads((ROOT/f"runs/exports/{row['job']}.json").read_bytes()) for row in cls.bindings}

    def read_job(self,job):return deepcopy(self.reports[job])

    def changed_runtime(self,change):
        binding=deepcopy(self.bindings[0])
        report=self.read_job(binding['job'])
        change(report)
        report['evidence_hash']=sha256(json.dumps(report['artifact'],sort_keys=True).encode()).hexdigest()
        binding['evidence_sha256']=report['evidence_hash']
        return binding,report

    def test_publication_requires_all_executed_controls_and_separate_reference(self):
        result=consumer.published(ROOT,self.read_job)
        self.assertEqual(result['counts'],{'satisfied':64})
        self.assertEqual(tuple(row['name'] for row in result['runs']),consumer.RUNS)
        self.assertEqual([row['counts'].get('violated',0) for row in result['runs']],[0,23,45,17,11,16,7])
        self.assertEqual(result['formal_or_source_equivalence'],'not_established')
        self.assertEqual(result['scoped_reviews']['reference']['whole_review_acceptance'],'incomplete')
        self.assertEqual(result['scoped_reviews']['clean_trace']['whole_review_acceptance'],'incomplete')

    def test_required_controls_cannot_be_missing_duplicated_or_substituted(self):
        for name in consumer.RUNS:
            with self.subTest(missing=name),self.assertRaises(Blocked):
                consumer.required_runs([deepcopy(row) for row in self.bindings if row['name']!=name])
        for field in ('name','job','workflow'):
            rows=deepcopy(self.bindings);rows[-1][field]=deepcopy(rows[-2][field])
            with self.subTest(duplicate=field),self.assertRaises(Blocked):consumer.required_runs(rows)

    def test_success_or_boolean_cannot_replace_source_control_violations(self):
        for counts in ({'satisfied':64},{'satisfied':63,'violated':True}):
            rows=deepcopy(self.bindings);rows[-1]['counts']=counts
            with self.subTest(counts=counts),self.assertRaises(Blocked):consumer.required_runs(rows)

    def test_final_review_respects_both_overall_and_requirement_vetoes(self):
        for overall in (True,False):
            with review_copy(self.index['review']) as (root,binding):
                response=json.loads((root/binding['response']['path']).read_bytes())
                target=response if overall else response['decisions'][consumer.REQUIREMENT]
                target['acceptance']='reject'
                replace_response(root,binding,response)
                with self.subTest(overall=overall),self.assertRaisesRegex(Blocked,'review_not_accepted'):
                    reviewed_candidates.reviewed(root,binding,consumer.REQUIREMENT)

    def test_reviewed_implementation_drift_is_rejected(self):
        with review_copy(self.index['review']) as (root,binding):
            source=root/'assessments/milestone-weighted-trace/contracts/Pool.sol'
            source.write_bytes(source.read_bytes()+b'\n')
            with self.assertRaisesRegex(Blocked,'source_changed'):
                reviewed_candidates.reviewed(root,binding,consumer.REQUIREMENT)

    def test_scoped_reference_review_veto_is_not_hidden_by_final_acceptance(self):
        with review_copy(self.index['reference_review']) as (root,binding):
            response=json.loads((root/binding['response']['path']).read_bytes())
            response['decisions']['specification_and_reference']='reject'
            replace_response(root,binding,response)
            with self.assertRaisesRegex(Blocked,'weighted_scoped_review_veto'):
                consumer.scoped_review(root,binding,('decisions','specification_and_reference'))

    def test_changed_reference_or_rehashed_frozen_labels_are_rejected(self):
        index=deepcopy(self.index)
        paths={index[key]['path'] for key in ('reference','frozen_reference')}
        with copied(paths) as root:
            path=root/index['frozen_reference']['path']
            frozen=json.loads(path.read_bytes());frozen['expected'][0]['expected']+=1
            index['frozen_reference']['sha256']=write_json(path,frozen)
            with self.assertRaisesRegex(Blocked,'weighted_frozen_reference_disagrees'):
                consumer.frozen_reference(root,index)
            reference=root/index['reference']['path']
            reference.write_bytes(reference.read_bytes()+b'\n')
            with self.assertRaisesRegex(Blocked,'weighted_transition_reference_changed'):
                weighted_transition_evidence.reference(root)

    def test_original_receipt_pin_rejects_rehashed_artifact(self):
        binding=deepcopy(self.bindings[0]);report=self.read_job(binding['job'])
        report['artifact']['observation']['status']='altered'
        report['evidence_hash']=sha256(json.dumps(report['artifact'],sort_keys=True).encode()).hexdigest()
        with self.assertRaisesRegex(Blocked,'package_artifact_mismatch'):
            consumer.runtime(ROOT,binding,lambda _:report)

    def test_rehashed_scalar_summary_must_agree_with_raw_logs(self):
        def change(report):report['artifact']['observation']['tools'][2]['observations'][0][1]+=1
        binding,report=self.changed_runtime(change)
        with self.assertRaisesRegex(Blocked,'package_raw_trace_mismatch'):
            consumer.runtime(ROOT,binding,lambda _:report)

    def test_rehashed_financial_state_must_agree_with_reference(self):
        def change(report):
            forge=report['artifact']['observation']['tools'][2]
            document=json.loads(forge['stdout'])
            logs=next(iter(document.values()))['test_results']['test_RecordObservations()']['logs']
            row=next(row for row in logs if row['topics']==[weighted_transition_evidence.STATE])
            raw=bytearray.fromhex(row['data'][2:]);raw[128+161+7]^=1;row['data']='0x'+raw.hex()
            forge['stdout']=json.dumps(document)
        binding,report=self.changed_runtime(change)
        with self.assertRaisesRegex(Blocked,'weighted_raw_transition_verdict_changed'):
            consumer.runtime(ROOT,binding,lambda _:report)

    def test_missing_raw_financial_snapshot_cannot_be_replaced_by_scalar_success(self):
        def change(report):
            forge=report['artifact']['observation']['tools'][2]
            document=json.loads(forge['stdout'])
            logs=next(iter(document.values()))['test_results']['test_RecordObservations()']['logs']
            logs.remove(next(row for row in logs if row['topics']==[weighted_transition_evidence.STATE]))
            forge['stdout']=json.dumps(document)
        binding,report=self.changed_runtime(change)
        with self.assertRaisesRegex(Blocked,'weighted_transition_evidence_incomplete'):
            consumer.runtime(ROOT,binding,lambda _:report)

    def test_other_job_cannot_supply_an_expected_binding(self):
        report=self.read_job(self.bindings[1]['job'])
        with self.assertRaisesRegex(Blocked,'weighted_runtime_job_substitution'):
            consumer.runtime(ROOT,self.bindings[0],lambda _:report)


if __name__=='__main__':unittest.main()
