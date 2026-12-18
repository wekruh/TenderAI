import unittest

from finetune.adaptive_fewshot import digest_text, select, shingles


def row(text, template):
    return {'messages': [{'role': 'user', 'content': text}], 'metadata': {'template': template}}


class AdaptiveSelectionTests(unittest.TestCase):
    def test_excludes_exact_near_and_repeated_template(self):
        query = 'the bidder must provide at least three similar contracts within the previous five years'
        train = [row(query, 'a'), row(query + ' please', 'b'), row('alpha beta gamma', 'c'),
                 row('different example text', 'c'), row('another independent example', 'd')]
        picks = select(query, train, [1, .99, .9, .8, .7], [shingles(r['messages'][0]['content']) for r in train])
        self.assertEqual(picks, [2, 4])

    def test_stable_ties_and_hash(self):
        train = [row('one', 'a'), row('two', 'b'), row('three', 'c')]
        self.assertEqual(select('query', train, [.5, .5, .5], [set()] * 3), [0, 1])
        self.assertEqual(digest_text('a'), digest_text('a'))


if __name__ == '__main__':
    unittest.main()
