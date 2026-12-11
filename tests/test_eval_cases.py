import json
import pathlib
import tempfile
import unittest

from core.evaluation.cases import load, normalize, run_check, validate

SNAPSHOT = [
    {'publication-number': '1-2025', 'form-type': 'competition', 'publication-date': '2025-02-03+01:00', 'classification-cpv': ['72000000'],
     'procedure-identifier': 'p1', 'buyer-name': {'eng': ['Agency A']}, 'notice-title': {'eng': 'Poland – IT – X'}},
    {'publication-number': '2-2025', 'form-type': 'result', 'publication-date': '2025-02-10+01:00', 'classification-cpv': ['48000000'],
     'procedure-identifier': 'p1', 'buyer-name': {'eng': ['Agency A']}, 'notice-title': {'eng': 'Poland – Software – X'}},
    {'publication-number': '3-2026', 'form-type': 'competition', 'publication-date': '2026-05-01+01:00', 'classification-cpv': ['72000000'],
     'buyer-name': {'deu': ['Stadt B']}, 'notice-title': {'eng': 'Germany – IT – Y'}},
]
DOCS = {'DOC': {'path': 'verification/documents/does_not_exist.pdf', 'sha256': 'x', 'url': 'u'}}
DRAFT = {'status': 'draft', 'reviewer': None}


def case(**kw):
    base = {'id': 'C1', 'question': 'q', 'category': 'structured', 'difficulty': 'easy', 'sources': ['database'],
            'expected_answer': 'a', 'review': dict(DRAFT)}
    base.update(kw)
    return base


class TestChecks(unittest.TestCase):
    def test_count_list_argmax(self):
        self.assertEqual(run_check({'kind': 'count', 'where': {'form_type': 'competition'}}, SNAPSHOT), 2)
        self.assertEqual(run_check({'kind': 'count', 'where': {'cpv': '48000000'}}, SNAPSHOT), 1)
        self.assertEqual(run_check({'kind': 'list', 'field': 'publication_number', 'where': {'has_procedure_id': False}}, SNAPSHOT), ['3-2026'])
        self.assertEqual(run_check({'kind': 'argmax', 'field': 'country', 'where': {}}, SNAPSHOT), ['Poland'])

    def test_shared_procedure(self):
        self.assertEqual(run_check({'kind': 'shared_procedure', 'where': {}}, SNAPSHOT), [['1-2025', '2-2025']])

    def test_rule_unknown_is_not_failure(self):
        expr = {'op': 'ge', 'field': 'years', 'value': 3}
        self.assertEqual(run_check({'kind': 'rule', 'expression': expr, 'facts': {}}, SNAPSHOT), 'unknown')
        self.assertEqual(run_check({'kind': 'rule', 'expression': expr, 'facts': {'years': {'value': 2}}}, SNAPSHOT), 'not_satisfied')


class TestValidation(unittest.TestCase):
    def run_validate(self, cases, reviewers=None):
        return validate(cases, snapshot=SNAPSHOT, documents=DOCS, reviewers=reviewers)

    def test_wrong_expected_value_is_error(self):
        errors, _, _ = self.run_validate([case(check={'kind': 'count', 'where': {}, 'expected': 99})])
        self.assertTrue(any('snapshot gives 3' in e for e in errors))

    def test_allowlisted_human_reviewer_passes(self):
        review = {'status': 'human_verified', 'reviewer': '  Alice Example ', 'drafted_by': 'AI assistant', 'reviewed_at': '2026-12-10'}
        errors, _, _ = self.run_validate([case(review=review)], reviewers=['alice example'])
        self.assertEqual(errors, [])

    def test_non_allowlisted_reviewer_fails(self):
        review = {'status': 'human_verified', 'reviewer': 'Alice Example', 'reviewed_at': '2026-12-10'}
        errors, _, _ = self.run_validate([case(review=review)])
        self.assertTrue(any('allowlist' in e for e in errors))

    def test_ai_names_are_blocked_as_whole_words(self):
        for name in ('ChatGPT', 'Anthropic Claude', ' claude'):
            with self.subTest(name=name):
                review = {'status': 'human_verified', 'reviewer': name, 'reviewed_at': '2026-12-10'}
                errors, _, _ = self.run_validate([case(review=review)], reviewers=[name])
                self.assertTrue(any('AI assistant' in e for e in errors))

    def test_aiden_is_not_blocked(self):
        review = {'status': 'human_verified', 'reviewer': 'Aiden', 'reviewed_at': '2026-12-10'}
        errors, _, _ = self.run_validate([case(review=review)], reviewers=['Aiden'])
        self.assertEqual(errors, [])

    def test_human_verified_requires_reviewed_at(self):
        review = {'status': 'human_verified', 'reviewer': 'Alice Example'}
        errors, _, _ = self.run_validate([case(review=review)], reviewers=['Alice Example'])
        self.assertTrue(any('reviewed_at' in e for e in errors))

    def test_reviewer_must_differ_from_drafter(self):
        review = {'status': 'human_verified', 'reviewer': 'Alice Example', 'drafted_by': ' alice example ', 'reviewed_at': '2026-12-10'}
        errors, _, _ = self.run_validate([case(review=review)], reviewers=['Alice Example'])
        self.assertTrue(any('differ from drafted_by' in e for e in errors))

    def test_missing_check_expected_is_error(self):
        errors, _, _ = self.run_validate([case(check={'kind': 'count', 'where': {}})])
        self.assertTrue(any('check.expected missing' in e for e in errors))

    def test_document_case_needs_evidence_and_known_document(self):
        errors, _, _ = self.run_validate([case(sources=['document'], category='factual')])
        self.assertTrue(any('needs evidence' in e for e in errors))
        errors, _, _ = self.run_validate([case(sources=['document'], category='factual', evidence=[{'document': 'NOPE', 'page': 1, 'quote': 'x'}])])
        self.assertTrue(any('unknown document' in e for e in errors))

    def test_missing_pdf_is_warning_not_pass(self):
        errors, warnings, report = self.run_validate([case(sources=['document'], category='factual', evidence=[{'document': 'DOC', 'page': 1, 'quote': 'x'}])])
        self.assertEqual(errors, [])
        self.assertEqual(report['evidence_quotes'], {'unchecked_pdf_missing': 1})
        self.assertTrue(any('PDFs are missing' in w for w in warnings))

    def test_multi_source_needs_two_kinds(self):
        errors, _, _ = self.run_validate([case(category='multi_source', sources=['document'], evidence=[{'document': 'DOC', 'page': 1, 'quote': 'x'}] * 2)])
        self.assertTrue(any('two source kinds' in e for e in errors))

    def test_duplicate_ids(self):
        c = case(check={'kind': 'count', 'where': {}, 'expected': 3})
        errors, _, _ = self.run_validate([c, dict(c)])
        self.assertTrue(any('duplicate' in e for e in errors))

    def test_normalize_pdf_text(self):
        self.assertIn(normalize('ISO 27001 certifi-\ncation   or equivalent'), normalize('must have ISO 27001 certification or equivalent.'))
        # EUSPA_OP_04_25 p41: a narrow table column hyphenates words and leaves a space before the comma
        pdf = 'T6 The Tenderer must pro-\nvide a reference to ex-\nactly 2 software devel-\nopment projects  in the \nleading role , success-\nfully executed'
        self.assertIn(normalize('must provide a reference to exactly 2 software development projects in the leading role, successfully executed'), normalize(pdf))

    def test_load_reports_bad_line(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / 'c.jsonl'
            p.write_text(json.dumps(case()) + '\n{bad\n')
            with self.assertRaises(ValueError):
                load(p)


class TestCheckedInCases(unittest.TestCase):
    def test_repository_cases_are_structurally_valid(self):
        errors, _, report = validate(load(), check_pdfs=False)
        self.assertEqual(errors, [])
        self.assertGreaterEqual(report['cases'], 20)


if __name__ == '__main__':
    unittest.main()
