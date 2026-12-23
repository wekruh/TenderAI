import unittest

from finetune.grounding_v2 import ground_candidate_v2, scoring_projection, verify_candidate
from finetune.grounding_diagnostics_v2 import diagnostic_atom_evidence, inspect_conditions
from finetune.schema_v2 import validate_target_v2


def ratio(op='ge', value=1.2):
    return {'type': 'financial_ratio', 'scope': 'company', 'mandatory': 'mandatory',
            'expression': {'op': op, 'field': 'current_ratio', 'value': value}}


class GroundingTests(unittest.TestCase):
    def test_literal_evidence_and_projection(self):
        text = 'Bidders must have a current ratio of no less than 1.2'
        envelope, audit = ground_candidate_v2(ratio(), text, {'source': 'test', 'page': 2})
        self.assertEqual(audit['status'], 'supported')
        self.assertFalse(validate_target_v2(envelope))
        self.assertEqual(envelope['expression']['evidence'], ['s0'])
        self.assertIn(envelope['provenance'][0]['quote'], text)
        self.assertEqual(scoring_projection(envelope), ratio())

    def test_sentence_final_decimal_diagnostic(self):
        text = 'Bidders must have a current ratio of no less than 1.2.'
        expr = ratio()['expression']
        self.assertEqual(diagnostic_atom_evidence(expr, text), text)
        self.assertIsNone(diagnostic_atom_evidence(ratio(value=1.25)['expression'], text))
        self.assertIsNone(diagnostic_atom_evidence(ratio(op='lt')['expression'], text))
        self.assertEqual(inspect_conditions(ratio(), text)['conditions'][0]['lexical_status'], 'matched')
        # Frozen whole-candidate experiment retains its original lexer.
        self.assertEqual(verify_candidate(ratio(), text)['status'], 'unknown')

    def test_wrong_value_operator_and_negation(self):
        text = 'Bidders must have a current ratio of no less than 1.2.'
        for candidate in (ratio(value=1.3), ratio(op='lt')):
            self.assertEqual(verify_candidate(candidate, text)['status'], 'unknown')
        self.assertEqual(verify_candidate(ratio(), 'Bidders are not required to have a current ratio of at least 1.2.')['status'], 'unknown')

    def test_unknown_never_becomes_negative(self):
        candidate = ratio()
        envelope, _ = ground_candidate_v2(candidate, 'No relevant evidence.', {'source': 'test'})
        self.assertEqual(envelope['status'], 'unknown')
        self.assertIsNone(envelope['expression'])

    def test_null_and_malformed(self):
        candidate = ratio()
        candidate['expression'] = None
        self.assertEqual(verify_candidate(candidate, '')['reason'], 'null_is_not_proof_of_absence')
        self.assertEqual(verify_candidate('not json', '')['status'], 'unknown')


if __name__ == '__main__':
    unittest.main()
