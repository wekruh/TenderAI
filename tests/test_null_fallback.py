import json
import unittest

from scripts.compare_v5_v7_null_fallback import null_route, replay


def output(expr, **overrides):
    return json.dumps({'type': 'past_projects', 'scope': 'company', 'mandatory': 'mandatory',
                       'expression': expr, **overrides})


class NullFallbackTests(unittest.TestCase):
    def setUp(self):
        self.old = output(None)
        self.expr = {'op': 'ge', 'field': 'similar_projects', 'value': 2}
        self.new = output(self.expr)
        self.source = 'The tenderer shall have at least 2 similar projects.'

    def test_explicit_grounded_count_only(self):
        self.assertTrue(null_route(self.source, self.old, self.new))
        self.assertTrue(null_route('The tenderer must have more than 2 comparable projects.',
                                   self.old, output({**self.expr, 'op': 'gt'})))

    def test_rejects_ambiguous_or_unsupported_cases(self):
        for source in ('Submit at least 2 relevant references.',
                       'The tenderer shall have at least 3 similar projects.',
                       'The tenderer shall not have at least 2 similar projects.',
                       'The tenderer shall have at least 2 similar projects in 5 years.',
                       'The tenderer shall have at least 2 similar projects in Germany.',
                       'The tenderer shall have at least 2 similar projects or equivalent.'):
            with self.subTest(source=source):
                self.assertFalse(null_route(source, self.old, self.new))
        self.assertFalse(null_route(self.source, self.new, self.new))
        self.assertFalse(null_route(self.source, self.old, output(self.expr, scope='staff')))
        self.assertFalse(null_route(self.source, self.old, output({**self.expr, 'window_years': 5})))
        self.assertFalse(null_route(self.source, self.old, 'invalid'))

    def test_replay_validates_ids(self):
        self.assertEqual(replay({'a': self.source}, {'a': self.old}, {'a': self.new}),
                         [{'id': 'a', 'route': 'grounded_null'}])
        with self.assertRaises(ValueError):
            replay({'a': self.source}, {'a': self.old}, {})
