"""Actual field/artifact binding tests, separate from synthetic pairing-response doubles."""
from copy import deepcopy
from hashlib import sha256
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools'), str(ROOT / 'src')]
from circom_proof_evidence import expected_artifacts
from tools.circom_relationships import RelationshipError

spec = importlib.util.spec_from_file_location('circom_relationship_worker',
    ROOT / 'research/advanced-program/engine-proposals/circom_proof_worker.py')
proposal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proposal)
with patch.dict(sys.modules, {'circom_relationship_worker': proposal}):
    import advanced_crypto_worker as worker


class ArtifactBinding(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.scratch = Path(directory.name)
        self.models = self.scratch / 'models'
        self.models.mkdir()
        source = (ROOT / 'fixtures/constraints/Conservation.circom').read_bytes()
        (self.models / 'Conservation.circom').write_bytes(source)
        self.compiler = {'tool': 'circom-r1cs', 'status': 'completed',
                         'source_sha256': sha256(source).hexdigest()}
        for kind, raw in expected_artifacts().items():
            (self.scratch / ('Conservation.' + kind)).write_bytes(raw)
            self.compiler[kind + '_hex'] = raw.hex()
            self.compiler[kind + '_sha256'] = sha256(raw).hexdigest()

    def bind(self, value=None):
        return worker.bind_compiler(self.compiler if value is None else value, self.scratch, self.models)

    def test_observed_bytes_bind_known_field_equation(self):
        bound = self.bind()
        self.assertEqual(bound['statement']['public'], ['total'])
        self.assertIn('no integer-conservation', bound['statement']['scope'])
        self.assertNotIn('statement', self.compiler)

    def test_receipt_and_actual_artifact_must_both_match(self):
        for name in ('r1cs', 'sym'):
            for suffix in ('_hex', '_sha256'):
                value = deepcopy(self.compiler)
                value[name + suffix] = '00'
                with self.subTest(name=name, suffix=suffix):
                    with self.assertRaises(RelationshipError):
                        self.bind(value)
            path = self.scratch / ('Conservation.' + name)
            previous = path.read_bytes()
            path.write_bytes(previous + b'\x00')
            with self.assertRaises(RelationshipError):
                self.bind()
            path.write_bytes(previous)

    def test_source_and_status_cannot_be_substituted(self):
        value = dict(self.compiler, status='failed')
        with self.assertRaises(RelationshipError):
            self.bind(value)
        (self.models / 'Conservation.circom').write_text('template Other() {}')
        with self.assertRaises(RelationshipError):
            self.bind()

    def test_pinned_compressed_sign_encoding(self):
        for first in (0x80, 0x9f, 0xc0, 0xdf):
            original = bytes([first]) + bytes(31)
            changed = worker.negate_compressed_g1(original)
            self.assertEqual(changed[0], first ^ 0x40)
            self.assertEqual(worker.negate_compressed_g1(changed), original)
        for bad in (b'', bytes(32), b'\x40' + bytes(31), '00' * 32):
            with self.assertRaises(RelationshipError):
                worker.negate_compressed_g1(bad)


if __name__ == '__main__':
    unittest.main()
