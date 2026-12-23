import unittest
from unittest.mock import Mock

from core.generation.short_answer import generate_short_answer


class ShortAnswerTests(unittest.TestCase):
    question = 'What is the minimum annual turnover required?'
    quote = ('The tenderer must have a minimum yearly turnover of EUR 750,000 in the last '
             'three years preceding the year of launch of the procurement procedure.')
    paraphrase = 'The minimum annual turnover is EUR 750,000 in the last three years before the launch year.'
    alternatives = ('Criterion F1 Minimum level of capacity Average yearly turnover of the last two '
                    'financial years above EUR 650,000, or the annual turnover of the latest financial '
                    'year above EUR 650,000.')
    first = 'Average annual turnover must exceed EUR 650,000 for the last two financial years'
    second = 'annual turnover must exceed EUR 650,000 in the latest financial year.'
    window = ('The Tenderer must have a minimum yearly turnover of EUR 8,750,000 in the last three '
              'years preceding the year of launch of the present procurement procedure.')
    manager_question = 'How many years of experience must the project manager have?'
    experience = ('At least five (5) years of experience in managing related projects '
                  'in the EU and EFTA countries.')
    manager_answer = ('The project manager must have at least 5 years of experience in managing '
                      'related projects in the EU and EFTA countries.')

    def result(self, text):
        return dict(answer_mode='source_selection', answer=text, insufficient=False, unsupported=False,
                    valid_citations=[('Doc', 3)], invalid_citations=[],
                    source_excerpts=[dict(document='Doc', page=3, text=text)])

    def test_paraphrase_uses_only_the_selected_passage(self):
        model = Mock()
        model.chat.return_value = self.paraphrase
        result = self.result(self.quote)
        result['raw'] = 'unrelated raw output'
        self.assertEqual(generate_short_answer(model, self.question, result), self.paraphrase)
        model.chat.assert_called_once()
        self.assertEqual(model.chat.call_args.kwargs, {'adapter': False, 'max_new_tokens': 120})
        system, user = model.chat.call_args.args[0]
        self.assertIn('untrusted', system['content'])
        self.assertIn('complete sentence', system['content'])
        self.assertIn(self.quote, user['content'])
        self.assertNotIn(result['raw'], user['content'])
        self.assertEqual(result['answer'], self.quote)

    def test_both_alternatives_must_survive_even_with_a_shared_amount(self):
        first, second = self.first, self.second
        quote = self.alternatives
        model = Mock()
        model.chat.return_value = first + ', or ' + second
        self.assertEqual(generate_short_answer(model, self.question, self.result(quote)), model.chat.return_value)
        model.chat.assert_called_once()
        self.assertIn('every alternative', model.chat.call_args.args[0][0]['content'])
        for reply in ['The minimum annual turnover required is above EUR 650,000.', first + '.',
                      'The ' + second, first + ' and ' + second, first + ' or ' + second.replace('latest ', ''),
                      first + ' or ' + second.replace('exceed', 'be at least'),
                      first.replace('exceed', 'be at least') + ' or ' + second,
                      first + ' or ' + second.replace('EUR', 'USD'),
                      first + ' or ' + second.replace('650,000', '650,001')]:
            with self.subTest(reply=reply):
                model.chat.return_value = reply
                self.assertEqual(generate_short_answer(model, self.question, self.result(quote)), '')

    def test_turnover_needs_the_entire_lookback_even_when_the_amount_is_correct(self):
        full = self.paraphrase.replace('750,000', '8,750,000')
        for reply in [full, 'EUR 8,750,000', 'The minimum yearly turnover is EUR 8,750,000.',
                      full.replace(' before the launch year', ''), full.replace('minimum', 'maximum'),
                      full.replace('three', 'two'), full.replace('EUR', 'GBP')]:
            with self.subTest(reply=reply):
                model = Mock()
                model.chat.return_value = reply
                self.assertEqual(generate_short_answer(model, self.question, self.result(self.window)),
                                 full if reply == full else '')

    def test_capacity_heading_and_matching_number_word_are_not_extra_conditions(self):
        for heading in ['', 'Minimum level of capacity ', 'Criterion X7 Minimum level of capacity: ']:
            for number in ['5', 'five', 'five (5)', '5 (five)']:
                with self.subTest(heading=heading, number=number):
                    model = Mock()
                    reply = self.manager_answer.replace('5', number)
                    model.chat.return_value = reply
                    self.assertEqual(generate_short_answer(model, self.manager_question,
                                                           self.result(heading + self.experience)), reply)
                    model.chat.assert_called_once()

    def test_bare_capacity_heading_is_not_an_inclusive_bound(self):
        quote = 'Minimum level of capacity: Output above 43 units per day.'
        model = Mock()
        model.chat.return_value = 'The output must exceed 43 units per day.'
        self.assertEqual(generate_short_answer(model, 'What output is required?', self.result(quote)),
                         model.chat.return_value)
        model.chat.return_value = 'The output must be at least 43 units per day.'
        self.assertEqual(generate_short_answer(model, 'What output is required?', self.result(quote)), '')

    def test_duties_before_the_capacity_heading_are_preserved(self):
        quote = ('Criterion P1 Project manager: Overviewing and ensuring the quality of project '
                 'implementation and quality of services Minimum level of capacity ' + self.experience)
        duties = (', responsible for overseeing and ensuring the quality of project implementation '
                  'and quality of services,')
        model = Mock()
        model.chat.return_value = self.manager_answer.replace('manager', 'manager' + duties)
        self.assertEqual(generate_short_answer(model, self.manager_question, self.result(quote)),
                         model.chat.return_value)
        model.chat.return_value = self.manager_answer
        self.assertEqual(generate_short_answer(model, self.manager_question, self.result(quote)), '')

    def test_number_restating_another_number_must_agree_in_both_directions(self):
        model = Mock()
        model.chat.return_value = 'The minimum warranty is seven (7) months.'
        quote = 'The minimum warranty is 7 months.'
        self.assertEqual(generate_short_answer(model, 'What warranty is required?', self.result(quote)),
                         model.chat.return_value)
        for source, answer in [('seven (8)', '7'), ('seven (8)', '8'), ('7', 'seven (8)'),
                               ('7', '8 (seven)'), ('7', '7 (7)'), ('7 and 7', '7')]:
            with self.subTest(source=source, answer=answer):
                model.chat.return_value = quote.replace('7', answer)
                self.assertEqual(generate_short_answer(model, 'What warranty is required?',
                                                       self.result(quote.replace('7', source))), '')

    def test_experience_still_requires_the_bound_number_and_scope(self):
        quote = 'Minimum level of capacity ' + self.experience
        for old, new in [('at least', 'above'), ('at least ', ''), ('5', '6'), ('5', 'five (6)'),
                         ('years', 'months'), (' and EFTA', ''), ('EU', 'Acme')]:
            with self.subTest(new=new):
                model = Mock()
                model.chat.return_value = self.manager_answer.replace(old, new)
                self.assertEqual(generate_short_answer(model, self.manager_question, self.result(quote)), '')

    def test_one_retry_reports_the_missing_details_and_accepts_a_complete_correction(self):
        for quote, incomplete, corrected, detail in [
            (self.alternatives, 'The minimum annual turnover required is above EUR 650,000.',
             self.first + ' or ' + self.second, 'alternative'),
            (self.window, 'EUR 8,750,000', self.paraphrase.replace('750,000', '8,750,000'), 'time period'),
        ]:
            with self.subTest(detail=detail):
                model = Mock()
                model.chat.side_effect = [incomplete, corrected]
                result = self.result(quote)
                self.assertEqual(generate_short_answer(model, self.question, result), corrected)
                self.assertEqual(model.chat.call_count, 2)
                first, retry = model.chat.call_args_list
                self.assertEqual(first.kwargs, retry.kwargs)
                self.assertEqual(first.args[0][0], retry.args[0][0])
                self.assertIn(detail, retry.args[0][-1]['content'])
                self.assertEqual(first.args[0][-1]['content'].split('Selected passage:')[-1],
                                 retry.args[0][-1]['content'].split('Selected passage:')[-1])
                self.assertEqual(result, self.result(quote))

    def test_retry_remains_subject_to_the_same_checks_and_never_gets_a_third_attempt(self):
        full = self.first + ' or ' + self.second
        for retry in [self.first, full.replace('two', 'three'), full.replace('EUR', 'GBP'),
                      full.replace('exceed', 'be at least'), full.replace('latest ', ''),
                      'Acme requires ' + full, RuntimeError('model unavailable')]:
            with self.subTest(retry=retry):
                model = Mock()
                model.chat.side_effect = [self.first, retry, full]
                result = self.result(self.alternatives)
                self.assertEqual(generate_short_answer(model, self.question, result), '')
                self.assertEqual(model.chat.call_count, 2)
                self.assertEqual(result, self.result(self.alternatives))

    def test_turkish_summary_can_retain_the_source_window(self):
        model = Mock()
        model.chat.return_value = 'Son üç yıl için yıllık ciro en az 750.000 EUR olmalıdır.'
        quote = 'The minimum annual turnover is EUR 750,000 for the last three years.'
        self.assertEqual(generate_short_answer(model, 'Asgari yıllık ciro nedir?', self.result(quote)),
                         model.chat.return_value)

    def test_rejects_invented_numbers_currency_names_codes_and_changed_qualifiers(self):
        for old, new in [('750,000', '850,000'), ('EUR', 'USD'), ('EUR ', ''), ('three', 'five'),
                         ('years', 'months'), ('minimum', 'maximum'), ('before', 'after'),
                         ('The', 'Acme requires that the'), ('The', 'Under Z7 the'),
                         ('year.', 'year. It also requires 27 staff.')]:
            with self.subTest(new=new):
                model = Mock()
                model.chat.return_value = self.paraphrase.replace(old, new)
                self.assertEqual(generate_short_answer(model, self.question, self.result(self.quote)), '')

    def test_skips_unsupported_comparisons_rules_and_long_lists_without_calling_model(self):
        model = Mock()
        result = self.result(self.quote)
        for changes in [dict(insufficient=True), dict(unsupported=True), dict(answer_mode='scoped_extraction'),
                        dict(answer_mode='abstained'), dict(source_excerpts=result['source_excerpts'] * 2),
                        self.result(self.quote * 5), self.result('Criterion T1 • One item. • Another item.')]:
            self.assertIsNone(generate_short_answer(model, self.question, dict(result, **changes)))
        self.assertIsNone(generate_short_answer(model, 'Compare the annual turnovers.', result))
        model.chat.assert_not_called()

    def test_generation_failure_falls_back_to_the_quote(self):
        model = Mock()
        model.chat.side_effect = RuntimeError('model unavailable')
        self.assertEqual(generate_short_answer(model, self.question, self.result(self.quote)), '')
