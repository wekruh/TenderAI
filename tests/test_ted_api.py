import datetime as dt
import io
import json
import sqlite3
import unittest
import urllib.error

from core.api.ted import TedError, build_query, first_text, request_body, search, store, summarize

NOTICE = {'publication-number': '123-2026', 'publication-date': '2026-12-01+01:00', 'form-type': 'competition',
          'notice-title': {'eng': 'Poland – IT services – Portal'}, 'buyer-name': {'pol': ['Urząd']},
          'classification-cpv': ['72000000', '72000000'], 'procedure-identifier': 'p-1'}


def db():
    c = sqlite3.connect(':memory:')
    c.execute('CREATE TABLE procedures(id TEXT PRIMARY KEY, title TEXT, country TEXT)')
    c.execute('CREATE TABLE notices(id TEXT PRIMARY KEY, procedure_id TEXT, published TEXT, form_type TEXT, source_url TEXT, raw_json TEXT)')
    return c


class TestTed(unittest.TestCase):
    def test_query_matches_snapshot_format(self):
        q = build_query(['72000000', '48000000'], dt.date(2026, 11, 1), dt.date(2026, 11, 30))
        self.assertEqual(q, 'classification-cpv IN (72000000, 48000000) AND publication-date >= 20261101 '
                            'AND publication-date <= 20261130 SORT BY publication-date DESC')
        body = request_body(q, 25)
        self.assertEqual((body['limit'], body['paginationMode'], body['scope']), (25, 'PAGE_NUMBER', 'ALL'))

    def test_invalid_input(self):
        for args in ([[], dt.date(2026, 1, 1), dt.date(2026, 1, 2)], [['7200'], dt.date(2026, 1, 1), dt.date(2026, 1, 2)],
                     [['72000000'], dt.date(2026, 2, 1), dt.date(2026, 1, 1)]):
            with self.assertRaises(ValueError):
                build_query(*args)
        with self.assertRaises(ValueError):
            request_body('q', 0)

    def test_search_success_and_errors(self):
        sent = {}

        def ok(req, timeout):
            sent['body'] = json.loads(req.data)
            return json.dumps({'notices': [NOTICE], 'totalNoticeCount': 7}).encode()
        notices, total = search(['72000000'], dt.date(2026, 11, 1), dt.date(2026, 11, 30), opener=ok)
        self.assertEqual((len(notices), total), (1, 7))
        self.assertIn('publication-number', sent['body']['fields'])

        def http_error(req, timeout):
            raise urllib.error.HTTPError(req.full_url, 400, 'Bad Request', {}, io.BytesIO(b'{"message":"bad query"}'))
        with self.assertRaisesRegex(TedError, 'HTTP 400'):
            search(['72000000'], dt.date(2026, 11, 1), dt.date(2026, 11, 30), opener=http_error)

        def offline(req, timeout):
            raise urllib.error.URLError('no route')
        with self.assertRaisesRegex(TedError, 'unreachable'):
            search(['72000000'], dt.date(2026, 11, 1), dt.date(2026, 11, 30), opener=offline)
        with self.assertRaises(TedError):
            search(['72000000'], dt.date(2026, 11, 1), dt.date(2026, 11, 30), opener=lambda r, t: b'<html>')
        with self.assertRaises(TedError):
            search(['72000000'], dt.date(2026, 11, 1), dt.date(2026, 11, 30), opener=lambda r, t: b'{"error": 1}')

    def test_summarize_and_store_upsert(self):
        s = summarize(NOTICE)
        self.assertEqual((s['title'], s['buyer'], s['cpv'], s['date']), ('Poland – IT services – Portal', 'Urząd', '72000000', '2026-12-01'))
        self.assertTrue(s['link'].endswith('123-2026'))
        self.assertEqual(first_text({'deu': 'x'}), 'x')
        c = db()
        self.assertEqual(store(c, [NOTICE, {'no-number': 1}]), (1, 0))
        self.assertEqual(store(c, [{**NOTICE, 'form-type': 'result'}]), (0, 1))
        self.assertEqual(c.execute('select form_type from notices').fetchone()[0], 'result')
        self.assertEqual(c.execute('select count(*) from procedures').fetchone()[0], 1)


if __name__ == '__main__':
    unittest.main()
