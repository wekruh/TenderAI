import json
import unittest

from core.generation.experimental_grounded import combine_ab, generate_b, validate_quotations


class ExperimentalGroundingTests(unittest.TestCase):
    def setUp(self):
        self.pages = {('Tender', 4): 'The minimum annual turnover is EUR 200,000 for three years.'}
        self.question = 'What minimum annual turnover is required?'

    def response(self, **changes):
        item = {'document': 'Tender', 'page': 4,
                'quote': 'The minimum annual turnover is EUR 200,000 for three years.'}
        item.update(changes)
        return json.dumps({'excerpts': [item]})

    def test_exact_quote_and_citation(self):
        result = validate_quotations(self.response(), self.question, self.pages)
        self.assertFalse(result['unsupported'])
        self.assertEqual(result['valid_citations'], [('Tender', 4)])

    def test_fabricated_value_page_or_document_rejected(self):
        for change in ({'quote': 'The minimum annual turnover is EUR 900,000 for three years.'},
                       {'page': 5}, {'document': 'Other'}, {'page': True}):
            with self.subTest(change=change):
                self.assertTrue(validate_quotations(self.response(**change),
                                                    self.question, self.pages)['insufficient'])

    def test_malformed_and_extra_claims_rejected(self):
        for raw in ('not json', '{"excerpts":[]}', '{"excerpts":[],"answer":"invented"}',
                    '{"excerpts":[{"document":"Tender","page":4,"quote":"fake"}]}'):
            self.assertTrue(validate_quotations(raw, self.question, self.pages)['unsupported'])

    def test_irrelevant_quote_rejected(self):
        result = validate_quotations(self.response(), 'When is the closing date?', self.pages)
        self.assertTrue(result['unsupported'])

    def test_truncated_negation_rejected(self):
        pages = {('Tender', 4): 'The contractor is not required to submit a turnover statement.'}
        raw = self.response(quote='required to submit a turnover statement.')
        self.assertTrue(validate_quotations(raw, 'Is a turnover statement required?', pages)['unsupported'])

    def test_model_failure_abstains(self):
        class Broken:
            def chat(self, *args, **kwargs):
                raise RuntimeError('unavailable')

        hits = [{'document_id': 'id', 'page': 4, 'context': 'The annual turnover is required.'}]
        self.assertTrue(generate_b(Broken(), self.question, hits, {'id': 'Tender'})['unsupported'])

    def test_model_receives_data_as_json_and_no_adapter(self):
        outer = self

        class Stub:
            def chat(self, messages, **kwargs):
                outer.assertFalse(kwargs['adapter'])
                payload = json.loads(messages[1]['content'])
                outer.assertEqual(payload['pages'][0]['document'], 'Tender')
                return outer.response()

        hits = [{'document_id': 'id', 'page': 4, 'context': self.pages[('Tender', 4)]}]
        self.assertFalse(generate_b(Stub(), self.question, hits, {'id': 'Tender'})['unsupported'])

    def test_combination_prefers_a_and_only_falls_back_to_validated_b(self):
        a = {'answer': 'A', 'insufficient': False, 'unsupported': False,
             'valid_citations': [('Tender', 4)]}
        b = validate_quotations(self.response(), self.question, self.pages)
        self.assertEqual(combine_ab(a, b)['combination_mode'], 'a')
        self.assertEqual(combine_ab({'insufficient': True}, b)['combination_mode'], 'b_fallback')
        self.assertTrue(combine_ab({}, {'unsupported': False, 'insufficient': False,
                                      'valid_citations': [('Tender', 4)]})['unsupported'])


if __name__ == '__main__':
    unittest.main()
