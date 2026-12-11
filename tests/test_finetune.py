import json
import pathlib
import unittest

from finetune.generate_synthetic import FAMILIES, HANDWRITTEN, build
from finetune.metrics import aggregate, atoms, score_one
from finetune.schema import parse_output, validate_target

ROOT = pathlib.Path(__file__).resolve().parents[1]
REF = {'type': 'financial_turnover', 'scope': 'company', 'mandatory': 'mandatory', 'expression': {'op': 'or', 'args': [
    {'op': 'gt', 'field': 'turnover_average', 'value': 650000, 'currency': 'EUR', 'window_years': 2},
    {'op': 'gt', 'field': 'turnover_latest_year', 'value': 650000, 'currency': 'EUR'}]}}


class TestSchema(unittest.TestCase):
    def test_parse_fenced_and_trailing_text(self):
        self.assertEqual(parse_output('```json\n{"a": {"b": "}"}}\n```'), {'a': {'b': '}'}})
        self.assertEqual(parse_output('Answer: {"x": 1} done'), {'x': 1})
        self.assertIsNone(parse_output('no json'))
        self.assertIsNone(parse_output('{"x": '))

    def test_validate_rejects_bad_fields_and_values(self):
        self.assertEqual(validate_target(REF), [])
        bad = json.loads(json.dumps(REF)); bad['expression']['args'][0]['field'] = 'revenue'
        self.assertTrue(validate_target(bad))
        bad = json.loads(json.dumps(REF)); bad['expression']['args'][0]['value'] = 'EUR 650,000'
        self.assertTrue(validate_target(bad))
        bad = json.loads(json.dumps(REF)); bad['expression']['args'][1]['role'] = 'x'
        self.assertTrue(validate_target(bad))
        self.assertTrue(validate_target({**REF, 'scope': 'everyone'}))


class TestMetrics(unittest.TestCase):
    def test_perfect_and_order_insensitive(self):
        swapped = json.loads(json.dumps(REF)); swapped['expression']['args'].reverse()
        s = score_one(json.dumps(swapped), REF)
        self.assertTrue(s['exact'] and s['logic_correct'] and s['schema_valid'])
        self.assertEqual((s['atom_tp'], s['atom_pred'], s['atom_ref']), (2, 2, 2))

    def test_partial_credit(self):
        pred = {**REF, 'expression': REF['expression']['args'][0]}  # missed the alternative
        s = score_one(json.dumps(pred), REF)
        self.assertFalse(s['exact']); self.assertFalse(s['logic_correct'])
        self.assertEqual((s['atom_tp'], s['atom_pred'], s['atom_ref']), (1, 1, 2))
        m = aggregate([s])
        self.assertEqual(m['atom_precision'], 1.0); self.assertEqual(m['atom_recall'], 0.5)

    def test_core_condition_ignores_missing_qualifier(self):
        ref = {**REF, 'expression': {'op': 'ge', 'field': 'similar_projects', 'value': 2, 'window_years': 3, 'domain': 'software_development'}}
        pred = {**REF, 'expression': {'op': 'ge', 'field': 'similar_projects', 'value': 2, 'window_years': 3}}
        s = score_one(json.dumps(pred), ref)
        self.assertEqual((s['atom_tp'], s['core_tp']), (0, 1))
        self.assertEqual(aggregate([s])['core_f1'], 1.0)

    def test_invalid_output(self):
        s = score_one('I cannot answer', REF)
        self.assertFalse(s['json_valid']); self.assertFalse(s['type'])
        self.assertFalse(s['null_correct']); self.assertFalse(s['logic_correct'])
        self.assertEqual(aggregate([s])['atom_recall'], 0.0)

    def test_invalid_output_gets_zero_for_null_reference(self):
        ref = {'type': 'other', 'scope': 'unknown', 'mandatory': 'unclear', 'expression': None}
        s = score_one('not JSON', ref)
        self.assertFalse(any(s[k] for k in ('json_valid', 'schema_valid', 'type', 'scope', 'mandatory', 'null_correct', 'logic_correct', 'exact')))

    def test_null_reference(self):
        ref = {'type': 'other', 'scope': 'unknown', 'mandatory': 'unclear', 'expression': None}
        self.assertTrue(score_one(json.dumps(ref), ref)['exact'])
        self.assertEqual(aggregate([score_one(json.dumps(ref), ref)])['atom_f1'], 1.0)

    def test_value_normalisation(self):
        self.assertEqual(atoms({'op': 'contains', 'field': 'certifications', 'value': 'ISO/IEC 27001'}),
                         atoms({'op': 'contains', 'field': 'certifications', 'value': 'iso 27001'}))


class TestSyntheticData(unittest.TestCase):
    def test_all_targets_valid_and_templates_disjoint(self):
        rows = build(seed=3, per_template=2)
        templates = {s: {r['metadata']['template'] for r in rows[s]} for s in rows}
        self.assertFalse(templates['train'] & templates['test_synthetic'])
        self.assertFalse(templates['train'] & templates['valid'])
        for split in rows.values():
            for r in split:
                self.assertEqual(validate_target(json.loads(r['messages'][-1]['content'])), [])
                self.assertTrue(r['metadata']['origin'].startswith('synthetic'))

    def test_every_family_trains(self):
        rows = build(seed=3, per_template=1)
        trained = {r['metadata']['family'] for r in rows['train']}
        self.assertEqual(set(FAMILIES) - trained, set())
        self.assertGreaterEqual(len(HANDWRITTEN), 10)

    def test_checked_in_files_match_generator_and_real_set(self):
        data = ROOT / 'data/finetune'
        rows = build()
        for split, expected in rows.items():
            lines = (data / f'{split}.jsonl').read_text(encoding='utf-8').splitlines()
            self.assertEqual(len(lines), len(expected), f'{split}: regenerate with finetune/generate_synthetic.py')
        real = [json.loads(l) for l in (data / 'test_real.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertTrue(real and all(r['metadata']['origin'] == 'real_document' for r in real))
        synthetic_inputs = {r['messages'][1]['content'] for s in rows.values() for r in s}
        self.assertFalse(synthetic_inputs & {r['messages'][1]['content'] for r in real})

    def test_real_set_has_no_eight_word_shingle_leakage(self):
        from finetune.leakage import find_leaks
        data = ROOT / 'data/finetune'
        real = [json.loads(line) for line in (data / 'test_real.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
        paths = [data / name for name in ('train.jsonl', 'train_v2.jsonl')]
        self.assertEqual(find_leaks(real, paths), [])


class TestSyntheticV2(unittest.TestCase):
    def test_v2_adds_train_only_examples_without_touching_held_out(self):
        from finetune.synthetic_v2 import build_v2
        train, extra = build_v2(per_template=2)
        base = build()
        self.assertEqual(len(train), len(base['train']) + len(extra))
        held = {r['messages'][1]['content'] for s in ('valid', 'test_synthetic') for r in base[s]}
        self.assertFalse(held & {r['messages'][1]['content'] for r in extra})
        for r in extra:
            self.assertEqual(validate_target(json.loads(r['messages'][-1]['content'])), [])
        # building v2 must not change the v1 generator output
        self.assertEqual(json.dumps(build()['test_synthetic']), json.dumps(base['test_synthetic']))

    def test_or_equivalent_is_single_condition(self):
        from finetune.synthetic_v2 import build_v2
        _, extra = build_v2(per_template=1)
        eq = [json.loads(r['messages'][-1]['content']) for r in extra if r['metadata']['family'] == 'v2_equivalent']
        self.assertTrue(eq and all(t['expression'].get('equivalent_accepted') is True and t['expression']['op'] == 'contains' for t in eq))


if __name__ == '__main__':
    unittest.main()


class TestFewShot(unittest.TestCase):
    def setUp(self):
        from finetune.fewshot import select_shots
        read = lambda n: [json.loads(l) for l in (ROOT / 'data/finetune' / n).read_text(encoding='utf-8').splitlines() if l.strip()]
        self.train, self.test = read('train.jsonl'), read('test_synthetic.jsonl')
        self.shots, self.skipped_goals = select_shots(
            self.train, 6, excluded_families={r['metadata']['family'] for r in self.test})

    def test_deterministic_and_distinct(self):
        from finetune.fewshot import select_shots
        excluded = {r['metadata']['family'] for r in self.test}
        self.assertEqual(self.shots, select_shots(self.train, 6, excluded_families=excluded)[0])
        templates = [s['metadata']['template'] for s in self.shots]
        self.assertEqual(len(self.shots), 6)
        self.assertEqual(len(set(templates)), 6)

    def test_examples_never_share_a_template_with_test(self):
        test_templates = {r['metadata']['template'] for r in self.test}
        self.assertFalse({s['metadata']['template'] for s in self.shots} & test_templates)

    def test_examples_never_share_a_family_with_synthetic_test(self):
        test_families = {r['metadata']['family'] for r in self.test}
        shot_families = {s['metadata']['family'] for s in self.shots}
        self.assertFalse(shot_families & test_families)

    def test_covers_or_and_turkish(self):
        from finetune.fewshot import TURKISH
        has_or = any((json.loads(s['messages'][-1]['content'])['expression'] or {}).get('op') == 'or' for s in self.shots)
        has_turkish = any(TURKISH.search(s['messages'][1]['content']) for s in self.shots)
        self.assertEqual(has_or, 'or' not in self.skipped_goals)
        self.assertEqual(has_turkish, 'turkish' not in self.skipped_goals)

    def test_with_shots_keeps_question_last(self):
        from finetune.fewshot import with_shots
        msgs = self.test[0]['messages'][:-1]
        out = with_shots(msgs, self.shots)
        self.assertEqual(out[0], msgs[0]); self.assertEqual(out[-1], msgs[-1])
        self.assertEqual([m['role'] for m in out[1:-1]], ['user', 'assistant'] * 6)
        self.assertEqual(with_shots(msgs, []), msgs)
