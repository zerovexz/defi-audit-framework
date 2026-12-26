"""Notice indexing must preserve missing provenance and verify retained bytes."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
from foundation import Blocked
import litesvm_notice_index as notices


class NoticeIndexTests(unittest.TestCase):
    def test_index_reproduces_every_crate_and_does_not_erase_five_missing_texts(self):
        result = notices.build(ROOT)
        saved = json.loads((ROOT / notices.OUTPUT).read_bytes())
        self.assertEqual(result, saved)
        self.assertEqual(result['selected_crates'], 314)
        self.assertEqual(result['status_counts']['exact_revision_notice_retained'], 111)
        self.assertEqual(len(result['remaining']), 5)
        self.assertFalse(result['redistribution_qualified'])
        qstring = next(row for row in result['crates'] if row['name'] == 'qstring')
        self.assertEqual(qstring['embedded_notices'][0]['member'], 'qstring-0.7.2/README.md')
        self.assertEqual(qstring['status'], 'bundled_embedded_permission')

    def test_altered_upstream_notice_rejected_before_a_crate_is_credited(self):
        original = notices.pinned

        def altered(root, path, pin, limit):
            if path.startswith('tools/vendor/litesvm-notices/raw/'):
                raise Blocked('notice_input_digest_mismatch')
            return original(root, path, pin, limit)

        with patch.object(notices, 'pinned', side_effect=altered), self.assertRaisesRegex(Blocked, 'digest_mismatch'):
            notices.build(ROOT)

    def test_index_publication_is_immutable(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'runs') as directory:
            root = Path(directory)
            notices.publish(root, {'crates': 1})
            notices.publish(root, {'crates': 1})
            with self.assertRaisesRegex(Blocked, 'index_changed'):
                notices.publish(root, {'crates': 2})


if __name__ == '__main__':
    unittest.main()
