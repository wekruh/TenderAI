import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from app.flow_page import _requirements
from app.flow_ui import fact_template, render_criteria, render_review_context
from core.decision_engine.validated import assess_requirement, evaluate
from core.growth.compare import compare_growth
from database.requirement_reviews import (linked_requirements, record_linked_review,
                                          record_requirement_review, source_contains)
from database.store import initialize


class RequirementReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        folder = Path(self.temp.name)
        source = folder / 'source.pdf'
        source.write_bytes(b'fixture source')
        self.document = hashlib.sha256(source.read_bytes()).hexdigest()
        self.conn = initialize(folder / 'test.sqlite')
        self.addCleanup(self.conn.close)
        self.conn.execute("insert into procedures(id) values ('P')")
        self.conn.execute("insert into documents(id,procedure_id,source_url,version,verification_status) values (?, 'P','local','v1','draft')", (self.document,))
        self.conn.execute('insert into pages values (?, 1, ?)', (self.document, 'F1 Turnover above 100 EUR.'))
        for ident, expression in [('a', {'op': 'gt', 'field': 'turnover', 'value': 100}),
                                  ('b', {'op': 'ge', 'field': 'turnover', 'value': 100})]:
            self.conn.execute('''insert into requirements
                (id,procedure_id,document_id,page,original_text,target,mandatory_status,expression_json,verification_status)
                values (?, 'P', ?, 1, 'Turnover above 100 EUR.', 'company','mandatory',?,'machine_extracted')''',
                              (ident, self.document, json.dumps(expression)))
        self.conn.execute('insert into review_candidates(id,document,page,original_text) values (?,?,1,?)',
                          ('c', str(source), 'F1 Turnover above 100 EUR.'))
        self.conn.commit()
        self.expression = {'op': 'gt', 'field': 'turnover', 'value': 100, 'currency': 'EUR'}

    def test_review_resolves_duplicate_expressions_and_scenario(self):
        rows = _requirements(self.conn, 'P')
        self.assertTrue(rows[0]['source_conflict'])
        record_linked_review(self.conn, 'c', 'a', 'Human', 'approved', self.expression, 'Threshold only')
        rows = _requirements(self.conn, 'P')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['verification_status'], 'human_verified')
        self.assertFalse(rows[0].get('source_conflict'))
        facts = {'turnover': {'value': 90, 'currency': 'EUR'}}
        self.assertEqual(assess_requirement(rows[0], facts)['status'], 'not_satisfied')
        output = compare_growth(rows, facts, [{'name': 'Increase', 'changes': {
            'turnover': {'value': 110, 'currency': 'EUR'}}}])
        self.assertEqual(output['results']['Increase']['opportunities'][0]['counts']['satisfied'], 1)
        record_linked_review(self.conn, 'c', 'a', 'Human', 'uncertain', None, 'Needs evidence')
        self.assertEqual(assess_requirement(_requirements(self.conn, 'P')[0], facts)['status'], 'unknown')

    def test_invalid_expression_and_source_mismatch_do_not_approve(self):
        with self.assertRaises(ValueError):
            record_linked_review(self.conn, 'c', 'a', 'Human', 'approved', {'op': 'or', 'args': []}, '')
        self.conn.execute("update pages set text='Different source'")
        self.assertFalse(linked_requirements(self.conn, self.conn.execute(
            "select * from review_candidates where id='c'").fetchone()))
        with self.assertRaises(ValueError):
            record_linked_review(self.conn, 'c', 'a', 'Human', 'approved', self.expression, '')

    def test_changed_version_does_not_inherit_approval(self):
        record_linked_review(self.conn, 'c', 'a', 'Human', 'approved', self.expression, '')
        self.conn.execute("update documents set version='v2'")
        self.assertEqual(_requirements(self.conn, 'P')[0]['verification_status'], 'machine_extracted')

    def test_direct_review_requires_matching_page_and_preserves_events(self):
        record_requirement_review(self.conn, 'a', 'Human', 'approved', self.expression, 'Threshold')
        self.assertEqual(_requirements(self.conn, 'P')[0]['verification_status'], 'human_verified')
        record_requirement_review(self.conn, 'a', 'Human', 'rejected', None, 'Recheck')
        self.assertEqual(_requirements(self.conn, 'P')[0]['verification_status'], 'rejected')
        self.assertEqual(self.conn.execute('select count(*) from review_events').fetchone()[0], 2)
        self.conn.execute("update pages set text='Unrelated'")
        with self.assertRaises(ValueError):
            record_requirement_review(self.conn, 'a', 'Human', 'approved', self.expression, '')

    def test_summary_review_never_evaluates_unreviewed_expression(self):
        record_requirement_review(self.conn, 'a', 'Human', 'summary_reviewed', None, 'Turnover above 100')
        row = _requirements(self.conn, 'P')[0]
        self.assertEqual(row['verification_status'], 'summary_reviewed')
        result = assess_requirement(row, {'turnover': {'value': 999, 'currency': 'EUR'}})
        self.assertEqual(result['status'], 'unknown')
        self.assertNotIn('preview_status', result)
        output = compare_growth([row], {'turnover': {'value': 999, 'currency': 'EUR'}}, [])
        self.assertEqual(output['results']['Baseline']['opportunities'][0]['counts']['satisfied'], 0)
        self.assertEqual(self.conn.execute('select reviewer from review_events').fetchone()[0], 'Human')
        with self.assertRaises(ValueError):
            record_requirement_review(self.conn, 'a', 'Human', 'summary_reviewed', self.expression, 'Summary')

    def test_presentation_hides_reviewer_but_audit_keeps_name(self):
        record_requirement_review(self.conn, 'a', 'Reviewer Name', 'approved', self.expression,
                                  'Threshold reviewed by Reviewer Name')
        row = _requirements(self.conn, 'P')[0]
        ui = Mock()
        render_review_context(ui, row)
        self.assertNotIn('Reviewer Name', str(ui.method_calls))
        self.assertEqual(self.conn.execute('select reviewer from review_events').fetchone()[0], 'Reviewer Name')

    def test_pdf_layout_matching_preserves_words_and_numbers(self):
        self.assertTrue(source_contains('Profiles designated as " Senior" require 7 years.',
                                        'Profiles designated as "Senior" require 7 years.'))
        self.assertTrue(source_contains('The tenderer’s pro-\n vide exactly 2 projects.',
                                        "The tenderer's provide exactly 2 projects."))
        self.assertFalse(source_contains('Exactly 2 projects.', 'Exactly 3 projects.'))
        self.assertFalse(source_contains('At least 12 million.', 'At least 2 million.'))

    def test_manual_evidence_and_cefr_are_conservative(self):
        manual = {'op': 'eq', 'field': 'reviewed_condition', 'value': True,
                  'requires_reviewed_evidence': True}
        self.assertEqual(evaluate(manual, {'reviewed_condition': {'value': True}}), 'unknown')
        self.assertEqual(evaluate(manual, {'reviewed_condition': {
            'value': True, 'evidence_reviewed': True, 'evidence': 'Synthetic review'}}), 'satisfied')
        self.assertEqual(evaluate(manual, {'reviewed_condition': {
            'value': False, 'evidence_reviewed': True, 'evidence': 'Synthetic review'}}), 'not_satisfied')
        language = {'op': 'cefr_ge', 'field': 'level', 'value': 'B2', 'language': 'English'}
        self.assertEqual(evaluate(language, {'level': {'value': 'C1', 'language': 'English'}}), 'satisfied')
        self.assertEqual(evaluate(language, {'level': {'value': 'B1', 'language': 'English'}}), 'not_satisfied')
        self.assertEqual(evaluate(language, {'level': {'value': 'C1', 'language': 'French'}}), 'unknown')
        self.assertEqual(evaluate(language, {'level': {'value': 'advanced', 'language': 'English'}}), 'unknown')
        self.assertEqual(evaluate({'op': 'eq', 'field': 'training', 'value': 10,
                                   'applicable': False}, {}), 'not_applicable')

    def test_conditional_evidence_and_empty_input_template(self):
        rule = {'op': 'and', 'args': [
            {'op': 'eq', 'field': 'disclosed', 'value': True, 'requires_reviewed_evidence': True},
            {'op': 'or', 'args': [
                {'op': 'eq', 'field': 'assisted', 'value': False, 'requires_reviewed_evidence': True},
                {'op': 'eq', 'field': 'supervised', 'value': True, 'requires_reviewed_evidence': True}]}]}
        template = fact_template(rule)
        self.assertTrue(all(fact['value'] is None and not fact['evidence_reviewed'] for fact in template.values()))
        facts = {'disclosed': {'value': True, 'evidence_reviewed': True, 'evidence': 'Synthetic'},
                 'assisted': {'value': True, 'evidence_reviewed': True, 'evidence': 'Synthetic'}}
        self.assertEqual(evaluate(rule, facts), 'unknown')
        facts['supervised'] = {'value': True, 'evidence_reviewed': True, 'evidence': 'Synthetic'}
        self.assertEqual(evaluate(rule, facts), 'satisfied')

    def test_criteria_table_shows_draft_help_only_for_pending_rules(self):
        reviewed = {'original_text': 'Reviewed criterion', 'page': 1, 'verification_status': 'human_verified'}
        pending = {'original_text': 'Pending criterion', 'page': 2, 'verification_status': 'summary_reviewed'}
        result = {'status': 'unknown'}
        ui = Mock()
        render_criteria(ui, [(reviewed, result)])
        self.assertFalse(ui.caption.called)
        table = str(ui.html.call_args_list[-1])
        self.assertNotIn('Draft check', table)
        self.assertIn('Human reviewed', table)
        self.assertIn('Unknown', table)
        ui.reset_mock()
        render_criteria(ui, [(reviewed, result), (pending, result)])
        self.assertTrue(any('await full rule review' in str(call) for call in ui.caption.call_args_list))
        self.assertTrue(any('Draft check applies' in str(call) for call in ui.caption.call_args_list))
        self.assertIn('Draft check', str(ui.html.call_args_list[-1]))
