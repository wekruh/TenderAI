"""Technical proposals are source-bound and never establish reviewed status."""
import hashlib
import unittest
from unittest.mock import patch

from core.decision_engine.source_groups import group_source_rows
from core.decision_engine.source_proposals import _proposals, proposal_for
from core.decision_engine.validated import assess_requirement, evaluate


class SourceProposalTests(unittest.TestCase):
    def test_all_proposals_are_explicitly_unreviewed(self):
        proposals = _proposals()
        self.assertEqual(len(proposals), 7)
        self.assertTrue(all(p['status'] == 'technical_proposal' for p in proposals))

    def test_proposal_requires_exact_source_identity(self):
        row = {'id': 'draft:x', 'procedure_id': 'P', 'document_id': 'doc',
               'page': 2, 'lot_id': None, 'version': 'v1', 'original_text': 'A source'}
        proposal = {'source_row_id': 'draft:x', 'procedure_id': 'P', 'document_id': 'doc',
                    'page': 2, 'lot_id': None, 'version': 'v1',
                    'text_sha256': hashlib.sha256(b'a source').hexdigest(),
                    'expression': {'op': 'eq', 'field': 'x', 'value': True}}
        with patch('core.decision_engine.source_proposals._proposals', return_value=[proposal]):
            self.assertIsNotNone(proposal_for(row))
            for change in ({'page': 3}, {'version': 'v2'}, {'original_text': 'Changed'},
                           {'document_id': 'other'}, {'procedure_id': 'other'}, {'lot_id': 'L'}):
                self.assertIsNone(proposal_for({**row, **change}))

    def test_corrected_hosting_proposal_requires_all_conditions(self):
        proposal = next(p for p in _proposals() if p['source_row_id'] == 'draft:hpc_sv1')
        facts = {'data_location': {'value': 'EU'}}
        self.assertEqual(evaluate(proposal['expression'], facts), 'unknown')
        facts.update(separate_hosting_environments={'value': 2}, quick_failover={'value': True})
        self.assertEqual(evaluate(proposal['expression'], facts), 'satisfied')
        row = {'document_id': 'doc', 'page': 1, 'original_text': 'source',
               'verification_status': 'machine_extracted', 'source_proposal': proposal}
        self.assertEqual(assess_requirement(row, facts)['status'], 'unknown')

    def test_exact_submitted_references_and_qualifiers(self):
        proposal = next(p for p in _proposals() if p['source_row_id'] == 'draft:euspa_t6')
        expr = proposal['expression']
        fact = {'value': 3, 'domain': 'software_development', 'leading_role': True,
                'window_years': 3, 'criterion': 'successfully_executed_in_production'}
        self.assertEqual(evaluate(expr, {'submitted_project_references': fact}), 'not_satisfied')
        fact['value'] = 2
        self.assertEqual(evaluate(expr, {'submitted_project_references': fact}), 'satisfied')
        del fact['leading_role']
        self.assertEqual(evaluate(expr, {'submitted_project_references': fact}), 'unknown')

    def test_conflict_remains_unknown_even_with_proposal(self):
        p = next(p for p in _proposals() if p['source_row_id'] == 'draft:euspa_t6')
        row = {'source_conflict': True, 'source_proposal': p}
        result = assess_requirement(row, {})
        self.assertEqual(result['status'], 'unknown')
        self.assertTrue(result['provisional'])


class ComparisonWarningTests(unittest.TestCase):
    def test_strict_threshold_mismatch_blocks_model_preview(self):
        from core.extraction.model_extractor import assess_extracted, comparison_warnings
        expr = {'op': 'ge', 'field': 'turnover_average', 'value': 650000, 'currency': 'EUR'}
        text = 'Average yearly turnover above EUR 650,000.'
        self.assertTrue(comparison_warnings(expr, text))
        parsed = {'type': 'financial_turnover', 'scope': 'company', 'mandatory': 'mandatory', 'expression': expr}
        result = assess_extracted(parsed, {}, {'document_id': 'doc', 'page': 1, 'original_text': text})
        self.assertEqual(result['reason'], 'source comparison mismatch')
        self.assertNotIn('preview_status', result)

    def test_matching_and_unrelated_thresholds_do_not_warn(self):
        from core.extraction.model_extractor import comparison_warnings
        self.assertFalse(comparison_warnings({'op': 'gt', 'field': 'x', 'value': 650000}, 'above EUR 650,000'))
        self.assertFalse(comparison_warnings({'op': 'ge', 'field': 'x', 'value': 3}, 'at least 3 years'))
        self.assertFalse(comparison_warnings({'op': 'ge', 'field': 'x', 'value': 5}, 'above EUR 650,000'))


if __name__ == '__main__':
    unittest.main()
