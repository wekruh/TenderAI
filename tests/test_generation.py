import json
import unittest
from unittest.mock import patch

from core.generation.answer import build_messages, check_citations, citation_excerpts, cited_pages, generate_answer, parse_answer

HITS = [{'document_id': 'a' * 64, 'page': 17, 'context': 'Average yearly turnover above EUR 650,000.'},
        {'document_id': 'b' * 64, 'page': 40, 'context': 'ISO 27001 certification or equivalent.'}]
NAMES = {'a' * 64: 'EuroHPC_admin', 'b' * 64: 'EUSPA_OP_04_25'}


class FakeModel:
    def __init__(self, reply):
        self.reply, self.calls = reply, []

    def chat(self, messages, adapter=False, max_new_tokens=300):
        self.calls.append((messages, adapter))
        return self.reply


class TestAnswer(unittest.TestCase):
    def test_messages_use_readable_names_and_prompt_file(self):
        msgs = build_messages('What turnover?', HITS, 'advanced', NAMES)
        self.assertIn('[document EuroHPC_admin page 17]', msgs[1]['content'])
        self.assertIn('JSON', msgs[0]['content'])
        self.assertIn('evidence', build_messages('q', HITS, 'baseline', NAMES)[0]['content'].lower())
        with self.assertRaises(ValueError):
            build_messages('q', HITS, 'other', NAMES)

    def test_experimental_prompt_preserves_threshold_alternatives(self):
        messages = build_messages('What turnover?', HITS, 'advanced_v2', NAMES)
        self.assertIn('each alternative', messages[0]['content'])
        self.assertIn('time period', messages[0]['content'])
        old = build_messages('What turnover?', HITS, 'advanced', NAMES)
        self.assertNotEqual(messages[0]['content'], old[0]['content'])
        parsed = parse_answer('{"answer":"EUR 650,000","citations":[]}', 'advanced_v2')
        self.assertTrue(parsed['json_valid'])

    def test_source_excerpt_preserves_alternative_and_requires_citation(self):
        hits = [{'document_id': 'a' * 64, 'page': 17,
                 'context': 'Average turnover above EUR 650,000 over two years, or latest-year turnover above EUR 650,000.'}]
        excerpts = citation_excerpts('EUR 650,000', [('EuroHPC_admin', 17)], hits, NAMES)
        self.assertEqual(len(excerpts), 1)
        self.assertIn('or latest-year', excerpts[0]['text'])
        self.assertEqual(citation_excerpts('EUR 650,000', [('Other', 17)], hits, NAMES), [])
        self.assertEqual(citation_excerpts('EUR 900,000', [('EuroHPC_admin', 17)], hits, NAMES), [])

    def test_cited_pages(self):
        self.assertEqual(cited_pages('see EUSPA_OP_04_25 page 40 and also p. 3'), [('EUSPA_OP_04_25', 40), (None, 3)])

    def test_parse_advanced_and_baseline(self):
        a = parse_answer(json.dumps({'answer': 'EUR 650,000', 'citations': [{'document': 'EuroHPC_admin', 'page': 17}], 'uncertainty': ''}), 'advanced')
        self.assertTrue(a['json_valid'])
        self.assertEqual(a['citations'], [('EuroHPC_admin', 17)])
        b = parse_answer('Insufficient evidence in the documents.', 'baseline')
        self.assertFalse(b['json_valid'])
        self.assertTrue(b['insufficient'])
        self.assertTrue(parse_answer('Not specified in the sources.', 'baseline')['insufficient'])

    def test_citation_check_flags_pages_not_retrieved(self):
        ok, bad = check_citations([('EuroHPC_admin', 17), ('EuroHPC_admin', 99), (None, 40)], HITS, NAMES)
        self.assertEqual(ok, [('EuroHPC_admin', 17)])
        self.assertEqual(bad, [('EuroHPC_admin', 99), (None, 40)])  # a bare page cannot be checked against the right tender

    def test_parse_id_style_citations(self):
        a = parse_answer(json.dumps({'answer': 'x', 'citations': [{'id': 'EuroHPC_admin_page_17', 'page': 17},
                                                                  {'id': 'EUSPA_OP_04_25', 'page': 41}]}), 'advanced')
        self.assertEqual(a['citations'], [('EuroHPC_admin', 17), ('EUSPA_OP_04_25', 41)])

    def test_citation_names_normalize_prefix_extension_case_and_page_suffix(self):
        for cited in ('document_EuroHPC_admin', 'EuroHPC_admin.pdf', 'DOCUMENT_eurohpc_admin_page_17'):
            ok, bad = check_citations([(cited, 17)], HITS, NAMES)
            self.assertEqual(ok, [(cited, 17)])
            self.assertEqual(bad, [])

    def test_procedure_style_names_keep_their_number(self):
        # 'OP_0024' must not be read as a page suffix ("p 0024"); run 2 D08 was hidden this way.
        hits = [{'document_id': 'c' * 64, 'page': 21, 'context': 'A minimum of three (3) PARFs shall be submitted.'}]
        names = {'c' * 64: 'EC_OP_2024_OP_0024'}
        cited = [('EC_OP_2024_OP_0024_page_21', 21), ('EC_OP_2024_OP_0024', 21), ('EC_OP_2024_OP_0024, page 21', 21)]
        ok, bad = check_citations(cited, hits, names)
        self.assertEqual((ok, bad), (cited, []))
        ok, bad = check_citations([('EC_OP_2024_OP_0099', 21), ('EC_OP_2024_O', 21)], hits, names)
        self.assertEqual(ok, [])  # different procedure numbers are different documents
        raw = '{"answer": "3", "citations": [{"id": "EC_OP_2024_OP_0024_page_21", "page": 21, "text": "the "Declaration" (3)"}]}'
        parsed = parse_answer(raw, 'advanced')  # invalid JSON: falls back to free-text citations
        self.assertEqual(check_citations(parsed['citations'], hits, names)[1], [])
        structured = parse_answer(json.dumps({'answer': '3', 'citations': [{'id': 'BUDG_2026_OP_0013_page_23', 'page': 23}]}), 'advanced')
        self.assertEqual(structured['citations'], [('BUDG_2026_OP_0013', 23)])

    def test_generate_marks_unsupported_i01_winner_shape(self):
        hit = {'document_id': 'a' * 64, 'page': 17,
               'context': 'Minimum annual turnover is EUR 650,000.'}
        model = FakeModel(json.dumps({'answer': 'Acme Ltd won EUROHPC/2026/OP/0004.',
                                      'citations': [{'document': 'document_EuroHPC_admin', 'page': 17}],
                                      'uncertainty': ''}))
        with patch('core.generation.answer.document_names', return_value=NAMES):
            result = generate_answer(model, 'Which company won EUROHPC/2026/OP/0004?', [hit], 'advanced')
        self.assertEqual(result['valid_citations'], [('document_EuroHPC_admin', 17)])
        self.assertTrue(result['unsupported'])
        self.assertFalse(result['insufficient'])

    def test_generate_supports_answer_terms_present_on_cited_page(self):
        hit = {'document_id': 'a' * 64, 'page': 17,
               'context': 'Average yearly turnover above EUR 650,000.'}
        model = FakeModel(json.dumps({'answer': 'Turnover is EUR 650,000.',
                                      'citations': [{'document': 'EuroHPC_admin.pdf', 'page': 17}],
                                      'uncertainty': ''}))
        with patch('core.generation.answer.document_names', return_value=NAMES):
            result = generate_answer(model, 'What turnover?', [hit], 'advanced')
        self.assertFalse(result['unsupported'])

    def test_support_check_normalizes_currency_and_written_multipliers(self):
        variants = ('EUR 650,000', '650 000 EUR', '650.000 €', 'EUR 650000', '0.65 million EUR')
        for answer in variants:
            hit = {'document_id': 'a' * 64, 'page': 17, 'context': 'Required turnover: 650 000 EUR.'}
            model = FakeModel(json.dumps({'answer': f'Turnover is {answer}.',
                                          'citations': [{'document': 'EuroHPC_admin', 'page': 17}],
                                          'uncertainty': ''}))
            with self.subTest(answer=answer), patch('core.generation.answer.document_names', return_value=NAMES):
                result = generate_answer(model, 'What turnover?', [hit], 'advanced')
            self.assertFalse(result['unsupported'])

    def test_sentence_initial_generic_capitalization_is_not_an_anchor(self):
        hit = {'document_id': 'a' * 64, 'page': 17, 'context': 'The document describes the project.'}
        model = FakeModel(json.dumps({'answer': 'The Project is described.',
                                      'citations': [{'document': 'EuroHPC_admin', 'page': 17}],
                                      'uncertainty': ''}))
        with patch('core.generation.answer.document_names', return_value=NAMES):
            result = generate_answer(model, 'What is described?', [hit], 'advanced')
        self.assertFalse(result['unsupported'])

    def test_invented_company_name_is_unsupported(self):
        hit = {'document_id': 'a' * 64, 'page': 17, 'context': 'The contractor must meet the turnover threshold.'}
        model = FakeModel(json.dumps({'answer': 'Acme Holdings won the contract.',
                                      'citations': [{'document': 'EuroHPC_admin', 'page': 17}],
                                      'uncertainty': ''}))
        with patch('core.generation.answer.document_names', return_value=NAMES):
            result = generate_answer(model, 'Who won?', [hit], 'advanced')
        self.assertTrue(result['unsupported'])

    def test_answer_without_anchors_is_supported_with_valid_citation(self):
        hit = {'document_id': 'a' * 64, 'page': 17, 'context': 'The requirement is described in the source.'}
        model = FakeModel(json.dumps({'answer': 'The requirement is described.',
                                      'citations': [{'document': 'EuroHPC_admin', 'page': 17}],
                                      'uncertainty': ''}))
        with patch('core.generation.answer.document_names', return_value=NAMES):
            result = generate_answer(model, 'What does it say?', [hit], 'advanced')
        self.assertFalse(result['unsupported'])

    def test_i01_shape_stays_unsupported(self):
        hit = {'document_id': 'a' * 64, 'page': 17, 'context': 'Minimum annual turnover is EUR 650,000.'}
        model = FakeModel(json.dumps({'answer': 'Acme Ltd won EUROHPC/2026/OP/0004.',
                                      'citations': [{'document': 'EuroHPC_admin', 'page': 17}],
                                      'uncertainty': ''}))
        with patch('core.generation.answer.document_names', return_value=NAMES):
            result = generate_answer(model, 'Who won?', [hit], 'advanced')
        self.assertTrue(result['unsupported'])

    def test_bare_numbers_do_not_establish_answer_support(self):
        hit = {'document_id': 'a' * 64, 'page': 17, 'context': 'There are 2 references and 19 pages.'}
        with patch('core.generation.answer.document_names', return_value=NAMES):
            for answer in ('2', '19', '3'):
                model = FakeModel(json.dumps({'answer': answer,
                    'citations': [{'document': 'EuroHPC_admin', 'page': 17}]}))
                result = generate_answer(model, 'What is required?', [hit], 'advanced')
                self.assertTrue(result['unsupported'])
                self.assertEqual(result['support_reason'], 'bare_quantity')

    def test_currency_must_be_adjacent_to_the_amount_in_evidence(self):
        hit = {'document_id': 'a' * 64, 'page': 17,
               'context': 'Page 19. Minimum turnover is EUR 70,000,000.'}
        with patch('core.generation.answer.document_names', return_value=NAMES):
            model = FakeModel(json.dumps({'answer': 'The turnover is EUR 19.',
                'citations': [{'document': 'EuroHPC_admin', 'page': 17}]}))
            self.assertTrue(generate_answer(model, 'What turnover?', [hit], 'advanced')['unsupported'])

    def test_isolated_location_and_currency_do_not_establish_requirements(self):
        hit = {'document_id': 'a' * 64, 'page': 17,
               'context': 'Cloud zones in Europe. Turnover above EUR 12\u00a0000\u00a0000.'}
        with patch('core.generation.answer.document_names', return_value=NAMES):
            for answer in ('Europe', 'EUR 12,000,000'):
                model = FakeModel(json.dumps({'answer': answer,
                    'citations': [{'document': 'EuroHPC_admin', 'page': 17}]}))
                result = generate_answer(model, 'What is required?', [hit], 'advanced')
                self.assertTrue(result['unsupported'])
            model = FakeModel(json.dumps({'answer': 'Turnover is EUR 12,000,000.',
                'citations': [{'document': 'EuroHPC_admin', 'page': 17}]}))
            self.assertFalse(generate_answer(model, 'What turnover?', [hit], 'advanced')['unsupported'])

    def test_malformed_advanced_output_is_never_supported(self):
        model = FakeModel('Turnover is EUR 650,000. See EuroHPC_admin page 17.')
        with patch('core.generation.answer.document_names', return_value=NAMES):
            result = generate_answer(model, 'What turnover?', HITS[:1], 'advanced')
        self.assertFalse(result['json_valid'])
        self.assertTrue(result['unsupported'])
        self.assertEqual(result['support_reason'], 'invalid_json')

    def test_generate_uses_base_model(self):
        model = FakeModel('{"answer": "EUR 650,000", "citations": ["page 17"], "uncertainty": ""}')
        r = generate_answer(model, 'What turnover?', HITS, 'advanced')
        self.assertFalse(model.calls[0][1])  # adapter off: RAG answers use the base model
        self.assertEqual(r['invalid_citations'], [(None, 17)])


if __name__ == '__main__':
    unittest.main()
