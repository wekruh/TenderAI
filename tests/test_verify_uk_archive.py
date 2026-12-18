import hashlib
import json
import unittest

from scripts.verify_uk_archive import ARCHIVE, pointer_value, verify


class ArchiveVerificationTests(unittest.TestCase):
    def test_pointer_and_exact_raw_record_hash(self):
        record = {'id': 'release', 'ocid': 'ocid', 'date': 'date', 'tender': {'a/b': ['Example text']}}
        raw = (json.dumps(record) + '\n').encode()
        pointer = '/tender/a~1b/0'
        self.assertEqual(pointer_value(record, pointer), 'Example text')
        ident = hashlib.sha256(('ocid\n' + pointer + '\nExample text').encode()).hexdigest()
        row = {'id': ident, 'text': 'Example text', 'review_status': 'unreviewed', 'training_approved': False,
               'source': {'archive_url': ARCHIVE, 'archive_line': 1, 'ocid': 'ocid', 'release_id': 'release',
                          'release_date': 'date', 'json_pointer': pointer,
                          'compiled_record_sha256': hashlib.sha256(raw).hexdigest()}}
        self.assertEqual(verify([row], [raw]), [])
        row['text'] = 'Changed'
        self.assertEqual(verify([row], [raw])[0][1], 'record_mismatch')

    def test_missing_lines_and_approved_rows_rejected(self):
        self.assertEqual(verify([{'id': 'a', 'training_approved': True}], [b'{}\n']), [('a', 'invalid_metadata')])
        row = {'id': 'b', 'review_status': 'unreviewed', 'training_approved': False,
               'source': {'archive_url': ARCHIVE, 'archive_line': 2}}
        self.assertEqual(verify([row], [b'{}\n']), [('b', 'line_not_found')])
