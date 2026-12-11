import json
import unittest

from core.generation.answer import build_messages, check_citations, cited_pages, generate_answer, parse_answer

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

    def test_cited_pages(self):
        self.assertEqual(cited_pages('see EUSPA_OP_04_25 page 40 and also p. 3'), [('EUSPA_OP_04_25', 40), (None, 3)])

    def test_parse_advanced_and_baseline(self):
        a = parse_answer(json.dumps({'answer': 'EUR 650,000', 'citations': [{'document': 'EuroHPC_admin', 'page': 17}], 'uncertainty': ''}), 'advanced')
        self.assertTrue(a['json_valid'])
        self.assertEqual(a['citations'], [('EuroHPC_admin', 17)])
        b = parse_answer('Insufficient evidence in the documents.', 'baseline')
        self.assertFalse(b['json_valid'])
        self.assertTrue(b['insufficient'])

    def test_citation_check_flags_pages_not_retrieved(self):
        ok, bad = check_citations([('EuroHPC_admin', 17), ('EuroHPC_admin', 99), (None, 40)], HITS, NAMES)
        self.assertEqual(ok, [('EuroHPC_admin', 17)])
        self.assertEqual(bad, [('EuroHPC_admin', 99), (None, 40)])  # a bare page cannot be checked against the right tender

    def test_parse_id_style_citations(self):
        a = parse_answer(json.dumps({'answer': 'x', 'citations': [{'id': 'EuroHPC_admin_page_17', 'page': 17},
                                                                  {'id': 'EUSPA_OP_04_25', 'page': 41}]}), 'advanced')
        self.assertEqual(a['citations'], [('EuroHPC_admin', 17), ('EUSPA_OP_04_25', 41)])

    def test_generate_uses_base_model(self):
        model = FakeModel('{"answer": "EUR 650,000", "citations": ["page 17"], "uncertainty": ""}')
        r = generate_answer(model, 'What turnover?', HITS, 'advanced')
        self.assertFalse(model.calls[0][1])  # adapter off: RAG answers use the base model
        self.assertEqual(r['invalid_citations'], [(None, 17)])


if __name__ == '__main__':
    unittest.main()
