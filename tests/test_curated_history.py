"""Exercise actual accepted retrieval chains with isolated in-memory tampering."""
from contextlib import ExitStack, contextmanager
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import curated_history as history
import defensive_knowledge as base
import history_curation
from foundation import Blocked, bounded_read


@contextmanager
def virtual_files(changes):
    def read(path, limit):
        name = Path(path).relative_to(ROOT).as_posix()
        if name not in changes:
            return bounded_read(path, limit)
        raw = changes[name]
        if len(raw) > limit:
            raise Blocked('test_input_exceeds_real_read_limit')
        return raw
    with ExitStack() as stack:
        for module in (history, base, history_curation):
            stack.enter_context(patch.object(module, 'bounded_read', side_effect=read))
        yield


class CuratedHistoryBoundary(unittest.TestCase):
    def setUp(self):
        self.index = json.loads((ROOT / history.INDEX).read_bytes())

    def changed_index(self):
        return virtual_files({history.INDEX: json.dumps(self.index).encode()})

    def test_real_combined_records_keep_attribution_and_assurance_separate(self):
        original = (ROOT / base.INDEX).read_bytes()
        result = history.search(ROOT, 'liquidity reserve accounting withdrawal', limit=8)
        self.assertEqual((result['record_count'], result['supplemental_source_records'], result['eligible_count']), (74, 32, 47))
        self.assertTrue(result['records'])
        for row in result['records']:
            self.assertNotIn(row['attribution'], ('unresolved', 'secondary_reported'))
            self.assertEqual(row['implementation_assurance'], 'not_established_by_retrieval')
            self.assertTrue(row['citations'])
        self.assertEqual((ROOT / base.INDEX).read_bytes(), original)

    def test_required_dependency_omission_regression(self):
        self.index['dependencies'].pop()
        with self.changed_index(), self.assertRaisesRegex(Blocked, 'required_dependency_set'):
            history.load(ROOT)

    def test_duplicate_or_unexpected_dependency_is_rejected(self):
        for replacement in (deepcopy(self.index['dependencies'][0]), {'path': 'src/unknown.py', 'sha256': '0' * 64}):
            changed = deepcopy(self.index)
            changed['dependencies'][-1] = replacement
            with virtual_files({history.INDEX: json.dumps(changed).encode()}), self.assertRaisesRegex(Blocked, 'required_dependency_set'):
                history.load(ROOT)

    def test_rehashed_unreviewed_dependency_cannot_activate(self):
        self.index['dependencies'][0]['sha256'] = '0' * 64
        with self.changed_index(), self.assertRaisesRegex(Blocked, 'unreviewed_dependency'):
            history.load(ROOT)

    def test_changed_dependency_or_retained_source_fails_closed(self):
        _, rows = history.load(ROOT)
        source = rows[0]['citations'][0]['source']['path']
        for path in (self.index['dependencies'][0]['path'], source):
            with self.subTest(path=path), virtual_files({path: (ROOT / path).read_bytes() + b' '}), self.assertRaises(Blocked):
                history.load(ROOT)

    def test_incomplete_receipt_is_rejected_even_after_index_rehash(self):
        reference = self.index['review']['receipt']
        receipt = json.loads((ROOT / reference['path']).read_bytes())
        receipt['status'] = 'incomplete'
        raw = json.dumps(receipt).encode()
        reference['sha256'] = sha256(raw).hexdigest()
        with virtual_files({history.INDEX: json.dumps(self.index).encode(), reference['path']: raw}), self.assertRaisesRegex(Blocked, 'review_veto'):
            history.load(ROOT)

    def test_substituted_payload_does_not_inherit_old_review(self):
        path = self.index['payload']['path']
        payload = json.loads((ROOT / path).read_bytes())
        payload['supplements'].pop()
        raw = json.dumps(payload).encode()
        self.index['payload']['sha256'] = sha256(raw).hexdigest()
        with virtual_files({history.INDEX: json.dumps(self.index).encode(), path: raw}), self.assertRaisesRegex(Blocked, 'unreviewed_binding'):
            history.load(ROOT)

    def test_query_shape_and_explicit_environment_filters(self):
        for question, limit in (('', 5), ('owner account', True), ('owner account', 9)):
            with self.assertRaises(Blocked):
                history.search(ROOT, question, limit=limit)
        self.assertEqual(history.search(ROOT, 'owner account', environment='UnadmittedEnvironment')['eligible_count'], 0)


if __name__ == '__main__':
    unittest.main()
