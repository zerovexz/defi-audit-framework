"""Check independently demonstrated compatibility and frozen benchmark boundaries."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
from foundation import Blocked
import external_engineering
import omni_benchmark
import package_compatibility


class ImportClosureTests(unittest.TestCase):
    def test_compiler_rejected_aliases_are_never_marked_pinned(self):
        for imported in ('contracts/../contracts/Lib.sol', 'contracts/./Lib.sol', 'contracts//Lib.sol'):
            sources = {'contracts/Main.sol': ('pragma solidity 0.8.30; import "' + imported + '"; contract Main {}').encode(),
                       'contracts/Lib.sol': b'pragma solidity 0.8.30; library Lib {}'}
            with self.subTest(imported=imported):
                result = package_compatibility.inspect_sources(sources)
                self.assertEqual(result['status'], 'unsupported')
                self.assertEqual(result['issues'][0]['code'], 'noncanonical_direct_import')

    def test_supported_relative_imports_and_exact_keys_remain_admitted(self):
        for imported in ('contracts/Lib.sol', './Lib.sol', '../contracts/Lib.sol', './unused/../Lib.sol'):
            self.assertEqual(package_compatibility.resolve('contracts/Main.sol', imported), 'contracts/Lib.sol')
        with self.assertRaises(Blocked):
            package_compatibility.resolve('contracts/Main.sol', '../../Lib.sol')


class FrozenBenchmarkTests(unittest.TestCase):
    def test_actual_frozen_cases_reconstruct_exactly_after_packet_factoring(self):
        for cycle in (1, 3):
            cases, _ = omni_benchmark.inputs(cycle)
            decoded = {}
            for row in omni_benchmark.factor(cases):
                decoded[row['id']] = row['full'] if 'full' in row else omni_benchmark.apply(decoded[row['base']], row['changes'])
            self.assertEqual(list(decoded.values()), cases)

    def test_duplicate_predictions_are_rejected_and_missing_cases_do_not_pass(self):
        cases = [{'id': 'W01'}, {'id': 'W02'}]
        labels = {'W01': {'verdict': 'satisfied', 'numeric': 0}, 'W02': {'verdict': 'violated', 'numeric': 1}}
        row = {'id': 'W01', 'verdict': 'satisfied', 'numeric': 0, 'production_assurance': False}
        with self.assertRaisesRegex(Blocked, 'duplicate_or_unknown'):
            omni_benchmark.grade_rows(cases, labels, {'judgments': [row, row]})
        result = omni_benchmark.grade_rows(cases, labels, {'judgments': [row]})
        self.assertEqual(result['correct_judgments'], 1)
        self.assertEqual(result['missed_violations'], 1)

    def test_boongle_dispatch_is_disabled_before_any_credential_or_network_access(self):
        with patch.object(external_engineering, 'credential', side_effect=AssertionError('credential access')):
            with self.assertRaisesRegex(Blocked, 'boongle_disabled'):
                external_engineering.run(ROOT, 'unused')


if __name__ == '__main__':
    unittest.main()
