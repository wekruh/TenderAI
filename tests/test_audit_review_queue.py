import unittest

from scripts.audit_review_queue import normalize, select_queue


class ReviewQueueTests(unittest.TestCase):
    def test_normalization_handles_pdf_spacing(self):
        self.assertEqual(normalize('Financial capac ity, EUR 50 000'), normalize('Financial capacity EUR 50000'))

    def test_selection_excludes_errors_and_prefers_expressions(self):
        def row(ident, expression, procedure='p'):
            return {'id': ident, 'procedure': procedure, 'candidate': {'type': 'other', 'expression': expression}}
        unknown, valid, rejected = row('1', None), row('2', {'op': 'eq'}), row('3', {'op': 'eq'})
        result = select_queue([(unknown, []), (valid, []), (rejected, ['file_mismatch'])], 2)
        self.assertEqual([r['id'] for r in result], ['2', '1'])
        self.assertNotIn('review_status', valid)
