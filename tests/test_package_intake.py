"""Package intake must stay passive and require explicit observation interfaces."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from foundation import Blocked
import package_intake as intake
from hashlib import sha256


class PackageIntakeBoundary(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = 'assessments/sample'
        self.write(self.source + '/contracts/Book.sol', 'pragma solidity 0.8.30; contract Book {}')
        self.recorder = 'contracts/Recorder.sol'
        self.write(self.source + '/' + self.recorder, 'pragma solidity 0.8.30; contract Recorder {}')
        raw = (ROOT / 'specifications/interfaces/adv-he4v2-k17.json').read_bytes()
        self.interface = 'specifications/interfaces/explicit.json'
        self.write(self.interface, raw)
        self.pin = sha256(raw).hexdigest()

    def write(self, path, value):
        destination = self.root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(value if isinstance(value, bytes) else value.encode())

    def draft(self, **changes):
        args = dict(root=self.root, source=self.source, name='intake-check', interface=self.interface,
            interface_pin=self.pin, recorder=self.recorder)
        args.update(changes)
        return intake.draft(**args)

    def test_metadata_does_not_infer_findings_or_execute_build_scripts(self):
        self.write(self.source + '/package.json', '{"scripts":{"postinstall":"exit 77"}}')
        with patch.object(intake.package_preparation, 'prepare', side_effect=AssertionError('must stay passive')):
            result = intake.inspect(self.root, self.source)
        self.assertTrue(result['missing_specifications'])
        self.assertEqual(result['engines_executed'], [])
        self.assertEqual(result['verified_findings'], [])
        self.assertEqual(result['suggested_requirements'], [])

    def test_preview_requires_explicit_recorder_and_never_writes_recipe(self):
        result = self.draft()
        self.assertFalse((self.root / result['path']).exists())
        self.assertEqual(result['recipe']['files']['tests'], [self.recorder])
        self.assertEqual(result['recipe']['files']['sources'], ['contracts/Book.sol'])
        self.assertFalse(result['execution_performed'])

    def test_selects_solidity_import_closure_across_production_subdirectories(self):
        self.write(f'{self.source}/contracts/Book.sol', 'import "./lib/Amounts.sol"; contract Book {}')
        self.write(f'{self.source}/contracts/lib/Amounts.sol', 'library Amounts {}')
        self.write(f'{self.source}/contracts/Recorder.sol', 'import "contracts/lib/Records.sol"; contract Recorder {}')
        self.write(f'{self.source}/contracts/lib/Records.sol', 'library Records {}')
        self.write(f'{self.source}/examples/Scratch.sol', 'contract Scratch {}')
        with self.assertRaisesRegex(Blocked, 'single_source_root_required'):
            self.draft()
        result = self.draft(entries=['contracts/Book.sol'])
        self.assertEqual(result['recipe']['source_root'], 'contracts')
        self.assertEqual(result['recipe']['files']['sources'],
                         ['contracts/Book.sol', 'contracts/lib/Amounts.sol', 'contracts/lib/Records.sol'])
        self.assertEqual(set(result['source_bindings']), {
            'contracts/Book.sol', 'contracts/lib/Amounts.sol', 'contracts/lib/Records.sol', self.recorder})

    def test_selection_rejects_malformed_roots_and_unapproved_imports(self):
        for entries in ([self.recorder], ['contracts/Absent.sol'], ['contracts/Book.sol'] * 2):
            with self.subTest(entries=entries), self.assertRaisesRegex(Blocked, 'distinct_production_paths'):
                self.draft(entries=entries)
        self.write(f'{self.source}/tests/Helper.sol', 'library Helper {}')
        for target in ('../tests/Helper.sol', './Recorder.sol', './Missing.sol'):
            with self.subTest(target=target), self.assertRaisesRegex(Blocked, 'not_in_production_inventory'):
                self.write(f'{self.source}/contracts/Book.sol', f'import "{target}"; contract Book {{}}')
                self.draft(entries=['contracts/Book.sol'])

    def test_selection_deduplicates_an_import_cycle(self):
        self.write(f'{self.source}/contracts/Book.sol', 'import "./Other.sol"; contract Book {}')
        self.write(f'{self.source}/contracts/Other.sol', 'import "./Book.sol"; contract Other {}')
        result = self.draft(entries=['contracts/Book.sol', 'contracts/Other.sol'])
        self.assertEqual(result['recipe']['files']['sources'], ['contracts/Book.sol', 'contracts/Other.sol'])

    def test_missing_recorder_or_interface_pin_is_rejected(self):
        for values in ({'recorder': 'contracts/Absent.sol'}, {'interface_pin': '0' * 64}):
            with self.subTest(values=values), self.assertRaises(Blocked):
                self.draft(**values)

    def test_recipe_write_is_identical_retry_only(self):
        result = self.draft(write=True)
        self.assertEqual(self.draft(write=True)['sha256'], result['sha256'])
        self.write(result['path'], b'previous independent work')
        with self.assertRaisesRegex(Blocked, 'existing_recipe_differs'):
            self.draft(write=True)
        self.assertEqual((self.root / result['path']).read_bytes(), b'previous independent work')

    def test_source_and_name_cannot_escape_the_admitted_workspace(self):
        for values in ({'source': '../outside'}, {'source': 'research/private'}, {'name': '../overwrite'}):
            with self.subTest(values=values), self.assertRaises(Blocked):
                self.draft(**values)

    def test_fixed_vyper_closure_includes_interface_and_requires_no_recorder(self):
        raw = (ROOT / 'specifications/interfaces/cycle2-vyper.json').read_bytes()
        self.write(self.interface, raw)
        for file in ('Custody.vy', 'Settlement.vy', 'CustodyABI.vyi'):
            self.write(f'{self.source}/{file}', (ROOT / 'assessments/cycle2-vyper' / file).read_bytes())
        pin = sha256(raw).hexdigest()
        result = self.draft(interface_pin=pin, recorder=None)
        self.assertEqual(result['recipe']['profile'], 'settlement-v1')
        self.assertEqual(result['recipe']['files']['tests'], [])
        self.assertIn('CustodyABI.vyi', result['source_bindings'])
        self.assertFalse((self.root / result['path']).exists())
        with self.assertRaisesRegex(Blocked, 'fixed_profile_has_no_supplied_recorder'):
            self.draft(interface_pin=pin)

    def test_fixed_native_profile_pins_only_the_approved_data_input(self):
        raw = (ROOT / 'specifications/interfaces/cycle2-native-go.json').read_bytes()
        self.write(self.interface, raw)
        data = (ROOT / 'assessments/cycle2-native/native-assessment.json').read_bytes()
        self.write(f'{self.source}/native-assessment.json', data)
        result = self.draft(interface_pin=sha256(raw).hexdigest(), recorder=None)
        self.assertEqual(result['recipe']['files']['sources'], ['native-assessment.json'])
        self.assertEqual(result['source_bindings']['native-assessment.json'], sha256(data).hexdigest())

    def test_observer_alone_or_rootless_source_cannot_create_recipe(self):
        (self.root / self.source / 'contracts/Book.sol').unlink()
        with self.assertRaisesRegex(Blocked, 'source_root_required'):
            self.draft()
        self.write(self.source + '/Book.sol', 'pragma solidity 0.8.30; contract Book {}')
        with self.assertRaisesRegex(Blocked, 'source_root_required'):
            self.draft()


if __name__ == '__main__':
    unittest.main()
