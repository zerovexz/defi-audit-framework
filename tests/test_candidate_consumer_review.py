"""External review's retained-artifact regression cases, adapted to exact export paths."""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
import package_evidence
import reviewed_candidates as consumer
import workflow_plan


def digest(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def index():
    return json.loads(consumer.pinned(ROOT, {'path': consumer.INDEX, 'sha256': consumer.INDEX_SHA256}))


@contextmanager
def review_copy(requirement):
    binding = deepcopy(index()['closures'][requirement]['review'])
    packet = json.loads(consumer.pinned(ROOT, binding['packet']))
    paths = {binding[key]['path'] for key in ('packet', 'receipt', 'response')}
    paths.update(packet['files'])
    with TemporaryDirectory(prefix='candidate-review-', dir=ROOT / 'runs') as directory:
        root = Path(directory)
        for path in paths:
            destination = root / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / path, destination)
        yield root, binding


def replace_response(root, binding, response):
    raw = json.dumps(response, sort_keys=True).encode()
    (root / binding['response']['path']).write_bytes(raw)
    binding['response']['sha256'] = sha256(raw).hexdigest()
    receipt_path = root / binding['receipt']['path']
    receipt = json.loads(receipt_path.read_bytes())
    receipt['response_sha256'] = binding['response']['sha256']
    raw = json.dumps(receipt, sort_keys=True).encode()
    receipt_path.write_bytes(raw)
    binding['receipt']['sha256'] = sha256(raw).hexdigest()


class ReviewGateTests(unittest.TestCase):
    requirement = 'callback-redemption-atomicity'

    def test_original_reviews_are_accepted(self):
        for requirement, closure in index()['closures'].items():
            with self.subTest(requirement=requirement):
                result = consumer.reviewed(ROOT, closure['review'], requirement)
                self.assertEqual(result['authority'], 'advisory_review_adjudicated_by_local_lead')

    def test_top_level_veto_is_preserved(self):
        with review_copy(self.requirement) as (root, binding):
            response = json.loads((root / binding['response']['path']).read_bytes())
            response['acceptance'] = 'reject'
            replace_response(root, binding, response)
            with self.assertRaisesRegex(Blocked, 'reviewed_candidate_review_not_accepted'):
                consumer.reviewed(root, binding, self.requirement)

    def test_requirement_veto_is_preserved(self):
        with review_copy(self.requirement) as (root, binding):
            response = json.loads((root / binding['response']['path']).read_bytes())
            response['decisions'][self.requirement]['acceptance'] = 'reject'
            replace_response(root, binding, response)
            with self.assertRaisesRegex(Blocked, 'reviewed_candidate_review_not_accepted'):
                consumer.reviewed(root, binding, self.requirement)

    def test_reviewed_source_drift_is_rejected(self):
        with review_copy(self.requirement) as (root, binding):
            packet = json.loads((root / binding['packet']['path']).read_bytes())
            path = root / next(iter(packet['files']))
            path.write_bytes(path.read_bytes() + b'\n')
            with self.assertRaisesRegex(Blocked, 'reviewed_candidate_source_changed'):
                consumer.reviewed(root, binding, self.requirement)


class RuntimeGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = index()
        cls.bindings = [binding for closure in cls.document['closures'].values() for binding in closure['runtime']]
        cls.reports = {binding['job']: json.loads((ROOT / f"runs/exports/{binding['job']}.json").read_bytes())
                       for binding in cls.bindings}
        cls.refs = {name: consumer.pinned(ROOT, binding, 32768) for name, binding in cls.document['references'].items()}
        cls.basket = cls.document['closures']['stable-basket-recovery']['runtime'][0]

    def read_job(self, job):
        return deepcopy(self.reports[job])

    def trace(self, report):
        binding = self.basket
        plan = workflow_plan.read(ROOT, binding['workflow']['path'], binding['workflow']['sha256'])
        package = plan['assertions']['packages'][binding['alias']]
        request = plan['packages'][binding['alias']]
        return package_evidence.trace(ROOT, report, package['project'], request['scope']['source'],
                                      package['manifest_sha256'], report['evidence_hash'])

    def test_actual_publication_preserves_separate_scopes(self):
        closures = consumer.published(ROOT, self.read_job)
        expected = {'callback-redemption-atomicity': (76, 64), 'stable-basket-recovery': (93, 61), 'withdrawal-backpressure': (64, 64)}
        for requirement, pair in expected.items():
            result = closures[requirement]
            self.assertEqual((result['counts']['satisfied'], result['reference_values_checked']), pair)
            self.assertEqual(result['formal_or_source_equivalence'], 'not_established')
            self.assertEqual(result['review']['kind'], 'AI_source_and_financial_specification_review')

    def test_forge_success_does_not_erase_control_violations(self):
        binding = next(row for row in self.bindings if row['name'] == 'broken')
        result = consumer.runtime(ROOT, binding, self.read_job, self.refs)
        self.assertEqual(result['counts'], {'satisfied': 65, 'violated': 11})
        self.assertEqual(result['reference_values_checked'], 0)

    def test_rehashed_artifact_cannot_replace_frozen_evidence(self):
        report = self.read_job(self.basket['job'])
        report['artifact']['observation']['status'] = 'tampered'
        report['evidence_hash'] = digest(report['artifact'])
        with self.assertRaises(Blocked):
            consumer.runtime(ROOT, self.basket, lambda _: report, self.refs)

    def test_scope_substitution_is_rejected(self):
        report = self.read_job(self.basket['job'])
        report['scope']['source'] += '.unreviewed'
        with self.assertRaisesRegex(Blocked, 'package_scope_mismatch'):
            self.trace(report)

    def test_typed_measurements_must_match_raw_logs_even_after_rehash(self):
        report = self.read_job(self.basket['job'])
        forge = report['artifact']['observation']['tools'][2]
        forge['observations'][0][-1] += 1
        report['evidence_hash'] = digest(report['artifact'])
        with self.assertRaisesRegex(Blocked, 'package_raw_trace_mismatch'):
            self.trace(report)

    def test_raw_sequence_is_decoded_independently(self):
        report = self.read_job(self.basket['job'])
        forge = report['artifact']['observation']['tools'][2]
        document = json.loads(forge['stdout'])
        results = next(iter(document.values()))['test_results']
        logs = results['test_RecordObservations()']['logs']
        row = next(row for row in logs if row['topics'][:1] == [package_evidence.TOPIC])
        row['data'] = '0x' + format(999, '064x') + row['data'][66:]
        forge['stdout'] = json.dumps(document)
        with self.assertRaisesRegex(Blocked, 'package_raw_trace_mismatch'):
            package_evidence.decode_forge(forge)

    def test_separate_arithmetic_must_agree_without_changing_recorder(self):
        refs = dict(self.refs)
        refs['basket'] += (b'\n_original_expected = expected\n'
            b'def expected(*args):\n    rows = list(_original_expected(*args))\n'
            b'    key, value = rows[0]\n    rows[0] = (key, value + 1)\n    return rows\n')
        with self.assertRaisesRegex(Blocked, 'reviewed_candidate_reference_disagrees'):
            consumer.runtime(ROOT, self.basket, self.read_job, refs)


if __name__ == '__main__':
    unittest.main()
