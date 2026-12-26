"""Synthetic boundary and evidence-contract tests; no tool adapters execute."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch


# Load only the proposed module against tiny filesystem/description interfaces.
# This deliberately does not import or inspect the live adapter dependency tree.
class SyntheticBlocked(RuntimeError):
    pass


def read_bytes(path, limit):
    data = Path(path).read_bytes()
    if len(data) > limit:
        raise SyntheticBlocked('bounded_read_limit')
    return data


foundation = types.ModuleType('foundation')
foundation.Blocked = SyntheticBlocked
foundation.bounded_read = read_bytes
foundation.local_path = lambda root, name: Path(root) / name
engines = types.ModuleType('engine_results')
engines.describe = lambda root: {}
module_path = Path(__file__).resolve().parents[1] / 'src' / 'requirement_register.py'
spec = importlib.util.spec_from_file_location('synthetic_requirement_register', module_path)
register = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {'foundation': foundation, 'engine_results': engines}):
    spec.loader.exec_module(register)


def taxonomy_text(overrides=None):
    overrides = overrides or {}
    chunks = ['# Synthetic taxonomy', '']
    for area in range(1, 21):
        body = overrides.get(area, '- Condition ' + str(area))
        chunks += [f'### {area}. Family {area}', '', '**Review question.** Is the declared condition enforced?',
                   '', body, '', f'References. [Family source][r{area}].', '']
    chunks += ['## Incident evidence', '### Recent reports with limited public detail',
               '- **Sovryn.** Incident status only.', '- **Moola.** Investigation only.',
               'References. [Later source][later].', '', '## Other evidence',
               '- Not a family condition.', '', '[later]: https://example.invalid/later']
    chunks += [f'[r{area}]: https://example.invalid/family/{area}' for area in range(1, 21)]
    return '\n'.join(chunks)


def engine(language='EVM', available=True):
    return {
        'language': language, 'capability': 'synthetic_controlled_execution',
        'status': 'available' if available else 'unavailable',
        'adapter': 'implemented', 'availability_basis': 'dependency_file_presence_only',
        'execution_readiness': 'unmeasured_until_verified_run',
        'integration_profile': {'configuration': 'synthetic_closed_profile', 'upstream_complete': False},
        'limitation': 'Synthetic closed profile only.',
    }


def local_item(**changes):
    result = {
        'id': 'sample', 'module': 'E', 'requirement': 'Atomic debit',
        'acceptance': 'Accept the debit or preserve both balances.',
        'assumptions': 'One bounded unsigned unit and two declared accounts.',
        'limitations': 'Synthetic two-account ledger; no token or production guarantee.',
        'catalog_methods': ['forge'], 'available_methods': ['forge'],
        'implementation': {'job': 'historical-job', 'sha256': 'a' * 64,
                           'support': 'implementation', 'tool': 'forge-package'},
        'abstract_model': None, 'other_evidence': None,
        'benchmark_checks': {}, 'operational_evidence': 'verified',
    }
    result.update(changes)
    return result


class RegisterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.write('defi-security-taxonomy.md', taxonomy_text())
        self.available = {'forge': engine(), 'gnark': engine('gnark'),
                          'litesvm': engine('Solana'), 'circom': engine('Circom')}
        self.describe = patch.object(register.engine_results, 'describe', return_value=self.available)
        self.describe.start()
        self.addCleanup(self.describe.stop)

    def write(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = value if isinstance(value, bytes) else value.encode('utf-8')
        path.write_bytes(data)
        return {'path': name, 'sha256': register._digest(data)}

    def document(self, name, value):
        return self.write(name, register._canonical(value))

    def build(self, items=None, **extra):
        coverage = {'requirements': items or [], 'total': 91, 'bounded_anchors': 73}
        coverage.update(extra)
        return register.build(self.root, coverage)

    def row(self, result, identity='LOCAL-sample'):
        return next(row for row in result['records'] if row['id'] == identity)

    def policy(self, identity='SCOPE-01-01', method='forge'):
        row = self.row(self.build(), identity)
        info = self.available[method]
        return {
            'method': method, 'adapter': method, 'review_status': 'approved',
            'reviewer': 'synthetic-reviewer', 'condition_sha256': row['condition_sha256'],
            'environment': info['language'], 'adapter_language': info['language'],
            'admitted_profile': info['integration_profile'],
            'relevance': 'Explicit synthetic obligation and closed adapter profile match.',
        }

    def quantitative(self):
        values = {
            'quantity_dimensions': {'balance': 'asset_units'}, 'denomination': 'TEST',
            'integer_width': 64, 'signedness': 'unsigned', 'scale': 1,
            'rounding_direction': 'exact', 'tolerance_value': 0,
            'tolerance_units': 'asset_units', 'input_domain': {'opening_balance': [0, 20]},
            'assumption_satisfiability': 'nonempty',
        }
        return {name: {'status': 'confirmed', 'value': value,
                       'basis': 'Synthetic reviewed declaration, not an execution claim.'}
                for name, value in values.items()}

    def runtime_bundle(self):
        row = self.row(self.build([local_item()]))
        obligation = row['obligation_sha256']
        source = self.write('artifacts/source.txt', 'synthetic source bytes')
        binary = self.write('artifacts/binary.bin', b'synthetic compiled bytes')
        recorder_source = self.write('artifacts/recorder.txt', 'synthetic recorder bytes')
        bindings = {'source': source}
        bindings['build'] = self.document('artifacts/build.json', {
            'obligation_sha256': obligation, 'source_sha256': source['sha256'], 'binary': binary})
        bindings['runtime'] = self.document('artifacts/runtime.json', {
            'obligation_sha256': obligation, 'identity': 'synthetic-runtime', 'version': 'test-only',
            'environment': 'synthetic', 'admitted_profile': 'two-account-example'})
        bindings['recorder'] = self.document('artifacts/recorder.json', {
            'obligation_sha256': obligation, 'identity': 'synthetic-recorder',
            'source': recorder_source, 'runtime_sha256': bindings['runtime']['sha256']})
        accepted = {'case': 'valid', 'status': 'accepted',
                    'pre_state': {'a': 10, 'b': 0}, 'post_state': {'a': 7, 'b': 3}}
        rejected = {'case': 'invalid', 'status': 'rejected',
                    'pre_state': {'a': 10, 'b': 0}, 'post_state': {'a': 10, 'b': 0}}
        observations = {'obligation_sha256': obligation, 'accepted': [accepted], 'rejected': [rejected]}
        observations.update({key + '_sha256': bindings[key]['sha256']
                             for key in ('source', 'build', 'runtime', 'recorder')})
        bindings['observations'] = self.document('artifacts/observations.json', observations)
        envelope = {
            'schema': 2, 'obligation_id': row['id'], 'obligation_sha256': obligation,
            'verdict': 'verified', 'evidence_kind': 'runtime_observation', 'bindings': bindings,
            'quantitative_requirements': self.quantitative(),
        }
        return envelope, observations

    def add_grading(self, envelope):
        bindings = envelope['bindings']
        obligation = envelope['obligation_sha256']
        bindings['specification'] = self.write('artifacts/specification.txt', 'independent synthetic debit specification')
        bindings['expected'] = self.document('artifacts/expected.json', {
            'obligation_sha256': obligation, 'origin': 'independent_specification',
            'author': 'synthetic-reference-author',
            'specification_sha256': bindings['specification']['sha256'],
            'results': [
                {'case': 'valid', 'status': 'accepted', 'post_state': {'a': 7, 'b': 3}},
                {'case': 'invalid', 'status': 'rejected', 'post_state': {'a': 10, 'b': 0}},
            ],
        })
        grader_source = self.write('artifacts/grader.txt', 'synthetic independent grader bytes')
        grader = {
            'obligation_sha256': obligation, 'identity': 'synthetic-grader',
            'author': 'synthetic-grader-author', 'source': grader_source,
            'status': 'completed', 'passed': True,
        }
        grader.update({key + '_sha256': bindings[key]['sha256']
                       for key in ('expected', 'observations', 'specification')})
        bindings['grader'] = self.document('artifacts/grader.json', grader)
        controls = {
            'obligation_sha256': obligation,
            'cases': [
                {'label': 'positive', 'case': 'valid', 'expected_status': 'accepted',
                 'observed_status': 'accepted', 'rationale': 'Admitted funded debit.'},
                {'label': 'opposed', 'case': 'invalid', 'expected_status': 'rejected',
                 'observed_status': 'rejected', 'rationale': 'Known disallowed debit.'},
            ],
        }
        controls.update({key + '_sha256': bindings[key]['sha256']
                         for key in ('expected', 'observations', 'grader')})
        bindings['controls'] = self.document('artifacts/controls.json', controls)
        envelope['independence'] = {
            name: {'status': 'independent', 'basis': 'Explicit synthetic reviewer attestation.'}
            for name in ('specification', 'grader')}
        return envelope

    def approve(self, envelope):
        reference = self.document('artifacts/envelope.json', envelope)
        self.document(register.REVIEW_PATH, {
            'schema': 2, 'authority': 'local_lead', 'decision': 'approved',
            'reviewer': 'synthetic-local-lead', 'obligations': {
                envelope['obligation_id']: {'obligation_sha256': envelope['obligation_sha256'],
                                            'artifacts': [reference]}}})

    def test_only_twenty_families_and_correct_references(self):
        sections, source = register.taxonomy(self.root)
        self.assertEqual(len(sections), 20)
        self.assertEqual(sum(len(section['items']) for section in sections), 20)
        self.assertEqual(sections[-1]['references'], ['https://example.invalid/family/20'])
        self.assertNotIn('Sovryn', str(sections))
        self.assertNotIn('Moola', str(sections))
        self.assertEqual(source['sha256'], register._digest((self.root / source['path']).read_bytes()))

    def test_every_heading_ends_family_scope(self):
        for heading in ('# Outside', '## Outside', '### Outside', '#### Outside', '##### Outside', '###### Outside'):
            with self.subTest(heading=heading):
                self.write('defi-security-taxonomy.md', taxonomy_text({1: '- Inside\n' + heading + '\n- Outside\nReferences. [Late][later].'}))
                sections, _ = register.taxonomy(self.root)
                self.assertEqual([item['text'] for item in sections[0]['items']], ['Inside'])
                self.assertEqual(sections[0]['references'], [])

    def test_duplicate_missing_and_unrecognized_family_identity_rejected(self):
        text = taxonomy_text()
        variants = [text.replace('### 20. Family 20', '### 19. Other family'),
                    text.replace('### 20. Family 20', '### Not a numbered family'),
                    text.replace('### 20. Family 20', '### 21. Other family'),
                    text.replace('### 20. Family 20', '### 20. Family 19')]
        for variant in variants:
            with self.subTest(variant=variant[-80:]):
                self.write('defi-security-taxonomy.md', variant)
                with self.assertRaises(SyntheticBlocked):
                    register.taxonomy(self.root)

    def test_missing_or_duplicate_review_question_rejected(self):
        text = taxonomy_text()
        question = '**Review question.** Is the declared condition enforced?'
        for variant in (text.replace(question, '', 1), text.replace(question, question + '\n' + question, 1)):
            self.write('defi-security-taxonomy.md', variant)
            with self.assertRaises(SyntheticBlocked):
                register.taxonomy(self.root)

    def test_first_line_reference_definition_is_retained(self):
        self.write('defi-security-taxonomy.md', '[first]: https://example.invalid/first\n' +
                   taxonomy_text().replace('[Family source][r1]', '[First][first]', 1))
        self.assertEqual(register.taxonomy(self.root)[0][0]['references'], ['https://example.invalid/first'])

    def test_dependency_presence_and_family_suggestions_do_not_promote(self):
        result = self.build()
        self.assertTrue(all(row['stage'] == 1 for row in result['records']))
        self.assertEqual(self.row(result, 'SCOPE-01-01')['integrated_methods'], [])
        self.assertIn('forge', self.row(result, 'SCOPE-01-01')['proposed_methods'])
        self.assertIsNone(result['attack_detection_percentage'])
        self.assertEqual(result['original_local_obligations'], 91)
        self.assertEqual(result['local_records_supplied'], 0)

    def test_no_circuit_to_sequencer_or_litesvm_to_move_promotion(self):
        self.write('defi-security-taxonomy.md', taxonomy_text({
            16: '- Sequencer censorship, selective inclusion, and downtime',
            17: '- Move/Sui resource or capability leakage and incorrect object ownership assumptions'}))
        result = self.build()
        self.assertEqual(self.row(result, 'SCOPE-16-01')['stage'], 1)
        self.assertEqual(self.row(result, 'SCOPE-17-01')['stage'], 1)

    def test_complete_reviewed_applicability_can_establish_only_stage_two(self):
        policy = self.policy()
        row = self.row(self.build(condition_applicability={'SCOPE-01-01': [policy]}), 'SCOPE-01-01')
        self.assertEqual(row['stage'], 2)
        self.assertEqual(row['integrated_methods'][0]['execution_readiness'], 'unmeasured_until_verified_run')
        self.assertEqual(row['stage4_confirmation'], 'unconfirmed')

    def test_incomplete_stale_or_broadened_applicability_does_not_promote(self):
        for field, value in [('environment', ''), ('reviewer', ''), ('adapter', 'other'),
                             ('condition_sha256', '0' * 64), ('admitted_profile', {'configuration': 'arbitrary'}),
                             ('adapter_language', 'Move')]:
            policy = self.policy()
            policy[field] = value
            with self.subTest(field=field):
                row = self.row(self.build(condition_applicability={'SCOPE-01-01': [policy]}), 'SCOPE-01-01')
                self.assertEqual(row['stage'], 1)
        policy = self.policy()
        self.available['forge']['status'] = 'unavailable'
        row = self.row(self.build(condition_applicability={'SCOPE-01-01': [policy]}), 'SCOPE-01-01')
        self.assertEqual(row['stage'], 1)

    def test_unknown_methods_and_reasons_are_not_filtered(self):
        item = local_item(catalog_methods=['candidate Future VM'], available_methods=['candidate Future VM'])
        row = self.row(self.build([item]))
        self.assertEqual(row['proposed_methods'], ['candidate Future VM'])
        self.assertIn('Unknown method', ' '.join(row['unavailable_methods'][0]['reasons']))

    def test_temporary_capital_is_not_itself_classified_as_a_weakness(self):
        self.write('defi-security-taxonomy.md', taxonomy_text({14: '- Flash-loan and flash-swap capital amplification'}))
        row = self.row(self.build(), 'SCOPE-14-01')
        self.assertEqual(row['taxonomy_item_kind'], 'enabling_technique')
        self.assertEqual(row['invariants_requested'], ['authority', 'solvency', 'accounting'])
        self.assertEqual(row['invariant_specification_status'], 'unconfirmed')

    def test_exact_assumption_and_outcome_classification(self):
        self.write('defi-security-taxonomy.md', taxonomy_text({
            8: '- Block number or block-time assumptions across chains\n- Permanently locked tokens or trapped native currency'}))
        result = self.build()
        self.assertEqual(self.row(result, 'SCOPE-08-01')['taxonomy_item_kind'], 'assumption')
        self.assertEqual(self.row(result, 'SCOPE-08-02')['taxonomy_item_kind'], 'outcome')

    def test_truthy_summary_objects_do_not_validate_stage_four_or_five(self):
        row = self.row(self.build([local_item(benchmark_checks={'claimed_pass': True})]))
        self.assertEqual(row['historical_claimed_stage'], 5)
        self.assertIsNone(row['review_validated_stage'])
        self.assertEqual(row['stage'], 1)
        self.assertEqual(row['implementation_evidence'], [])
        self.assertEqual(row['independently_graded_evidence'], [])
        self.assertTrue(row['unsupported_functionality'])
        self.assertEqual(row['stage4_confirmation'], 'unconfirmed')

    def test_compiler_and_crypto_summaries_do_not_become_mathematical_assurance(self):
        for support, kind in [('compiler', 'compiler_metadata'), ('proof', 'cryptographic_verification')]:
            item = local_item(implementation=None, other_evidence={'support': support, 'tool': 'unknown'})
            row = self.row(self.build([item]))
            self.assertEqual(row['historical_claimed_stage'], 3)
            self.assertIsNone(row['review_validated_stage'])
            self.assertEqual(row['evidence_kinds'], [kind])
            self.assertEqual(row['stage'], 1)

    def test_all_reported_kinds_are_preserved_without_promotion(self):
        for kind in register.EVIDENCE_KINDS:
            item = local_item(implementation=None, other_evidence={'evidence_kind': kind})
            row = self.row(self.build([item]))
            self.assertEqual(row['evidence_kinds'], [kind])
            self.assertIsNone(row['review_validated_stage'])

    def test_prose_quantities_and_shared_solvers_do_not_confirm_structured_fields(self):
        item = local_item(assumptions='uint64 TEST units, floor, zero tolerance; Z3 and cvc5 agree.')
        row = self.row(self.build([item]))
        self.assertTrue(all(v['status'] == 'unconfirmed' for v in row['quantitative_requirements'].values()))
        self.assertTrue(all(v['status'] == 'unconfirmed' for v in row['independence'].values()))

    def test_self_asserted_coverage_review_is_not_a_trusted_manifest(self):
        row = self.row(self.build([local_item()], review_evidence={'LOCAL-sample': {'trusted': True}}))
        self.assertIsNone(row['review_validated_stage'])

    def test_complete_synthetic_runtime_binding_validates_stage_four_contract(self):
        envelope, _ = self.runtime_bundle()
        self.approve(envelope)
        row = self.row(self.build([local_item()]))
        self.assertEqual(row['review_validated_stage'], 4)
        self.assertEqual(row['stage5_confirmation'], 'unconfirmed')
        self.assertTrue(any('Stage 5 unconfirmed' in reason for reason in row['review_missing']))
        self.assertEqual(row['independence']['solver']['status'], 'unconfirmed')
        self.assertEqual(self.row(self.build([local_item()]), 'SCOPE-01-01')['stage'], 1)

    def test_missing_runtime_bindings_reject_promotion(self):
        for name in ('source', 'build', 'runtime', 'recorder', 'observations'):
            envelope, _ = self.runtime_bundle()
            envelope['bindings'].pop(name)
            self.approve(envelope)
            with self.subTest(binding=name):
                self.assertIsNone(self.row(self.build([local_item()]))['review_validated_stage'])

    def test_changed_artifact_bytes_reject_promotion(self):
        envelope, _ = self.runtime_bundle()
        self.approve(envelope)
        self.write(envelope['bindings']['source']['path'], 'changed source')
        row = self.row(self.build([local_item()]))
        self.assertIsNone(row['review_validated_stage'])
        self.assertIn('digest_mismatch', ' '.join(row['review_missing']))

    def test_cross_obligation_and_runtime_mismatches_reject_promotion(self):
        envelope, observations = self.runtime_bundle()
        observations['runtime_sha256'] = '0' * 64
        envelope['bindings']['observations'] = self.document('artifacts/observations.json', observations)
        self.approve(envelope)
        self.assertIsNone(self.row(self.build([local_item()]))['review_validated_stage'])
        envelope, _ = self.runtime_bundle()
        self.approve(envelope)
        self.assertIsNone(self.row(self.build([local_item(acceptance='A different obligation.')]))['review_validated_stage'])

    def test_rejection_measurement_must_preserve_recorded_state(self):
        envelope, observations = self.runtime_bundle()
        observations['rejected'][0]['post_state']['a'] = 9
        envelope['bindings']['observations'] = self.document('artifacts/observations.json', observations)
        self.approve(envelope)
        self.assertIsNone(self.row(self.build([local_item()]))['review_validated_stage'])

    def test_boolean_and_number_substitution_cannot_validate_rollback_or_expected_state(self):
        envelope, observations = self.runtime_bundle()
        observations['rejected'][0]['post_state']['b'] = False
        envelope['bindings']['observations'] = self.document('artifacts/observations.json', observations)
        self.approve(envelope)
        self.assertIsNone(self.row(self.build([local_item()]))['review_validated_stage'])
        envelope, _ = self.runtime_bundle()
        self.add_grading(envelope)
        expected = json.loads((self.root / envelope['bindings']['expected']['path']).read_text())
        expected['results'][1]['post_state']['b'] = False
        envelope['bindings']['expected'] = self.document('artifacts/expected.json', expected)
        self.approve(envelope)
        row = self.row(self.build([local_item()]))
        self.assertEqual(row['review_validated_stage'], 4)
        self.assertIn('expected_result_disagrees', ' '.join(row['review_missing']))

    def test_complete_synthetic_grading_contract_can_validate_stage_five(self):
        envelope, _ = self.runtime_bundle()
        self.add_grading(envelope)
        self.approve(envelope)
        row = self.row(self.build([local_item()]))
        self.assertEqual(row['review_validated_stage'], 5)
        self.assertEqual(row['stage5_confirmation'], 'confirmed')
        self.assertEqual(row['independence']['cryptographic_library']['status'], 'unconfirmed')

    def test_missing_expected_grader_or_controls_keeps_stage_five_unconfirmed(self):
        for name in ('expected', 'grader', 'controls', 'specification'):
            envelope, _ = self.runtime_bundle()
            self.add_grading(envelope)
            envelope['bindings'].pop(name)
            self.approve(envelope)
            with self.subTest(binding=name):
                row = self.row(self.build([local_item()]))
                self.assertEqual(row['review_validated_stage'], 4)
                self.assertEqual(row['stage5_confirmation'], 'unconfirmed')

    def test_absent_independence_or_opposed_control_prevents_stage_five(self):
        envelope, _ = self.runtime_bundle()
        self.add_grading(envelope)
        envelope['independence']['specification'] = {'status': 'shared', 'basis': 'Shared specification.'}
        self.approve(envelope)
        self.assertEqual(self.row(self.build([local_item()]))['review_validated_stage'], 4)
        envelope, _ = self.runtime_bundle()
        self.add_grading(envelope)
        controls = json.loads((self.root / envelope['bindings']['controls']['path']).read_text())
        controls['cases'] = controls['cases'][:1]
        envelope['bindings']['controls'] = self.document('artifacts/controls.json', controls)
        self.approve(envelope)
        self.assertEqual(self.row(self.build([local_item()]))['review_validated_stage'], 4)

    def test_unconfirmed_units_block_runtime_promotion(self):
        envelope, _ = self.runtime_bundle()
        envelope['quantitative_requirements']['integer_width'] = {'status': 'unconfirmed', 'value': None}
        self.approve(envelope)
        self.assertIsNone(self.row(self.build([local_item()]))['review_validated_stage'])

    def test_typed_model_requires_bound_nonempty_model_result(self):
        row = self.row(self.build([local_item()]))
        obligation = row['obligation_sha256']
        model = self.write('artifacts/model.txt', 'finite synthetic mathematical model')
        specification = self.write('artifacts/specification.txt', 'independent synthetic identity')
        result = {'obligation_sha256': obligation, 'verdict': 'verified',
                  'model_sha256': model['sha256'], 'specification_sha256': specification['sha256'],
                  'assumption_domain': 'nonempty', 'domain': {'x': [0, 1]},
                  'exhaustive': True, 'finite_bound': 'x in {0,1}'}
        envelope = {'schema': 2, 'obligation_id': row['id'], 'obligation_sha256': obligation,
                    'verdict': 'verified', 'evidence_kind': 'bounded_exhaustive_model',
                    'quantitative_requirements': self.quantitative(),
                    'bindings': {'model': model, 'specification': specification,
                                 'result': self.document('artifacts/result.json', result)}}
        self.approve(envelope)
        self.assertEqual(self.row(self.build([local_item()]))['review_validated_stage'], 3)
        result['assumption_domain'] = 'empty'
        envelope['bindings']['result'] = self.document('artifacts/result.json', result)
        self.approve(envelope)
        self.assertIsNone(self.row(self.build([local_item()]))['review_validated_stage'])

    def test_duplicate_local_ids_and_unsafe_paths_are_rejected(self):
        with self.assertRaises(SyntheticBlocked):
            self.build([local_item(), local_item()])
        for path in ('../outside', '/absolute', 'C:/absolute', 'a/../outside', 'a\\outside'):
            with self.subTest(path=path), self.assertRaises(SyntheticBlocked):
                register._artifact(self.root, {'path': path, 'sha256': 'a' * 64})

    def test_published_reads_only_v2_and_preserves_old_publication(self):
        old = self.document('research/advanced-program/requirement-register.json', {'immutable': True})
        self.document(register.PUBLICATION_PATH, {'schema': 2, 'synthetic': True})
        before = (self.root / old['path']).read_bytes()
        self.assertEqual(register.published(self.root), {'schema': 2, 'synthetic': True})
        self.assertEqual((self.root / old['path']).read_bytes(), before)


if __name__ == '__main__':
    unittest.main()
