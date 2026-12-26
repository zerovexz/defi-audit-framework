"""Check explicit price conversions and preserved approval/evidence boundaries."""
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
import package_preparation
import verification
import workflow_evidence
import workflow_plan
import specification_authoring
from cycle3_package_inputs import convert


class ConversionTests(unittest.TestCase):
    def test_conversion_retains_explicit_basis_and_changes_only_the_declared_dimension(self):
        node = convert('a', 'asset-a-unit', 2)
        facts = {'a': {'unit': 'asset-a-unit'}}
        self.assertEqual(verification.term(node, facts), ('quote-unit', {'a'}))
        self.assertEqual(verification.evaluate_term(node, {'a': {'value': 7}}), 14)
        original = deepcopy(node)
        verification.term(node, facts)
        self.assertEqual(original, node)

    def test_fraction_reference_checks_floor_and_ceil_including_signed_intermediate_values(self):
        for amount in range(-8, 9):
            for rounding in ('floor', 'ceil'):
                node = dict(convert('a', 'asset-a-unit', 3), denominator=2, rounding=rounding)
                value = Fraction(amount * 3, 2)
                expected = value.numerator // value.denominator if rounding == 'floor' else -(-value.numerator // value.denominator)
                self.assertEqual(verification.evaluate_term(node, {'a': {'value': amount}}), expected)

    def test_bad_units_unreviewed_basis_and_unbounded_factors_are_rejected(self):
        facts = {'a': {'unit': 'asset-a-unit'}}
        for change in ({'from_unit': 'shares'}, {'unit': 'asset-a-unit'}, {'basis': ''}, {'basis': 'line\nbreak'},
                       {'numerator': 0}, {'numerator': True}, {'denominator': 0},
                       {'denominator': 2**64}, {'rounding': 'nearest'}):
            with self.subTest(change=change), self.assertRaisesRegex(Blocked, 'invalid_reviewed_unit_conversion'):
                verification.term(dict(convert('a', 'asset-a-unit', 2), **change), facts)

    def test_conversion_does_not_silently_relabel_an_unconverted_sum(self):
        predicate = {'relation': 'equal', 'left': {'fact': 'a'}, 'right': {'value': 14, 'unit': 'quote-unit'}}
        with self.assertRaisesRegex(Blocked, 'mixed_units'):
            verification.comparison(predicate, {'a': {'unit': 'asset-a-unit'}})

    def test_depth_limit_still_applies_to_conversion_chains(self):
        node = {'fact': 'a'}
        unit = 'asset-a-unit'
        for index in range(9):
            next_unit = 'unit-' + str(index)
            node = dict(convert('a', unit, 2), operand=node, unit=next_unit)
            unit = next_unit
        with self.assertRaisesRegex(Blocked, 'expression_too_deep'):
            verification.term(node, {'a': {'unit': 'asset-a-unit'}})


class PreparationTests(unittest.TestCase):
    def test_original_94_check_input_is_now_supported_without_editing_the_frozen_policy(self):
        commitment = json.loads((ROOT / 'research/product-cycle3/input-commitment.json').read_bytes())
        row = commitment['inputs']['cycle3-basket']
        self.assertEqual(sha256((ROOT / row['interface']['path']).read_bytes()).hexdigest(), row['interface']['sha256'])
        preview = package_preparation.prepare(ROOT, row['recipe']['path'], row['recipe']['sha256'])
        self.assertEqual(preview['status'], 'ready_for_review')
        self.assertEqual(len(preview['assertion_draft']['checks']), 94)

    def test_file_bound_remains_finite_and_reports_a_specific_diagnostic(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'runs') as folder:
            root = Path(folder)
            path = root / 'specifications/interfaces/too-large.json'
            path.parent.mkdir(parents=True)
            path.write_bytes(b' ' * (verification.PLAN_BYTES + 1))
            with self.assertRaisesRegex(Blocked, 'preparation_json_file_limit_or_type'):
                package_preparation.pinned(root, 'specifications/interfaces/too-large.json', '0' * 64, package_preparation.INTERFACE)

    def test_existing_check_count_limit_is_not_widened(self):
        commitment = json.loads((ROOT / 'research/product-cycle3/input-commitment.json').read_bytes())
        row = commitment['inputs']['cycle3-basket']
        policy = package_preparation.interface(ROOT, row['interface'])
        recipe = json.loads((ROOT / row['recipe']['path']).read_bytes())
        policy['checks'] += [dict(policy['checks'][0], id='extra-' + str(index)) for index in range(3)]
        with self.assertRaisesRegex(Blocked, 'invalid_assertion_plan'):
            package_preparation.draft_plan(ROOT, recipe, policy, '0' * 64, '0' * 64)

    def test_explicit_conversion_authoring_and_approval_preview_show_the_price_basis(self):
        conversion = {'from_unit': 'asset-a-unit', 'numerator': 2, 'denominator': 1,
                      'rounding': 'floor', 'basis': 'Educational fixed price, reviewed independently.'}
        result = specification_authoring.create(ROOT, 'conversion', 'quoted-value', 'stable-basket-recovery',
            'quote-unit', ['asset-a', 'priced-a'], None, 'Fixed two quote units per A.', 'No price feed.', conversion=conversion)
        self.assertEqual(result['required_measurements'], {'asset-a': {'unit': 'asset-a-unit'}, 'priced-a': {'unit': 'quote-unit'}})
        self.assertEqual(result['check']['assert']['left']['basis'], conversion['basis'])
        recipe = json.loads((ROOT / 'research/product-cycle3/preparation/cycle3-basket.json').read_bytes())
        approval = recipe['workflow']
        preview = workflow_plan.preview(workflow_plan.read(ROOT, approval['path'], approval['sha256']))
        self.assertTrue(preview['reviewed_unit_conversions'])
        self.assertTrue(all(row['basis'] and row['unit'] == 'quote-unit' for row in preview['reviewed_unit_conversions']))


class SolanaReaderTests(unittest.TestCase):
    def evidence(self):
        result = json.loads((ROOT / 'research/product-cycle2/acceptance/cycle2-solana.json').read_bytes())
        report = json.loads((ROOT / f"runs/exports/{result['packages']['package']['job']}.json").read_bytes())
        workflow = json.loads((ROOT / 'specifications/workflows/cycle2-solana.json').read_bytes())
        plan = json.loads((ROOT / workflow['assertions']['path']).read_bytes())
        return report, plan['packages']['package']

    def test_fresh_solana_evidence_reuses_generic_reader_without_historical_project_name(self):
        report, package = self.evidence()
        checked = workflow_evidence.checked(report, package, root=ROOT)
        self.assertEqual(checked, report)
        self.assertEqual(verification.values(checked, package)[0], 'available')

    def test_project_generalization_still_rejects_wrong_project_and_engine_scope(self):
        report, package = self.evidence()
        with self.assertRaisesRegex(Blocked, 'litesvm_scope_mismatch'):
            workflow_evidence.checked(report, dict(package, project='another-project'), root=ROOT)
        report['scope']['engines'] = ['native-admitted']
        with self.assertRaisesRegex(Blocked, 'litesvm_scope_mismatch'):
            workflow_evidence.checked(report, package, root=ROOT)


if __name__ == '__main__':
    unittest.main()
