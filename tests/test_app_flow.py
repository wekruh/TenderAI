"""Fast, offline AppTest coverage for the guided user flow."""
import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

try:
    from streamlit.testing.v1 import AppTest
    import numpy, pandas  # noqa: F401 -- loaded before patch.dict(sys.modules) so a restore cannot drop them
except ImportError:
    AppTest = None

ROOT = pathlib.Path(__file__).resolve().parents[1]


class FakeSearch:
    def search(self, query, **kwargs):
        self.scope = kwargs.get('procedure_ids')
        return [dict(document_id='doc-1', page=3, context='Tender text excerpt', text='Tender text excerpt', retrieval_score=0.2)]


@unittest.skipIf(AppTest is None, 'Streamlit is not installed in this Python environment')
class AppFlowTests(unittest.TestCase):
    def setUp(self):
        from database.store import initialize
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = pathlib.Path(self.temp.name) / 'flow.sqlite'
        self.conn = initialize(self.db_path)
        self._seed_data()
        import streamlit as st
        st.cache_resource.clear()
        self.patches = [
            patch('database.store.initialize', side_effect=lambda: __import__('database.store', fromlist=['connect']).connect(self.db_path)),
            patch('database.store.seed', return_value=None),
            patch('app.search_cache.get_search', return_value=FakeSearch()),
            patch.dict(sys.modules, {'core.models.local_model': __import__('types').SimpleNamespace(DEFAULT_ADAPTER='adapter', DEFAULT_BASE='base')}),
            patch.dict(sys.modules, {'app.model_cache': __import__('types').SimpleNamespace(get_model=lambda *args: object())}),
            patch('core.generation.answer.generate_answer', return_value={
                'answer': 'Verified test answer', 'citations': [('doc-1', 3)],
                'valid_citations': [('doc-1', 3)], 'invalid_citations': [],
                'uncertainty': '', 'json_valid': True, 'insufficient': False,
                'unsupported': False, 'raw': '{}'}),
        ]
        self.patch_mocks = [p.start() for p in self.patches]
        self.app = AppTest.from_file(str(ROOT / 'app/main.py'), default_timeout=10).run()

    def tearDown(self):
        import streamlit as st
        st.cache_resource.clear()
        for p in reversed(self.patches): p.stop()
        self.conn.close()
        self.temp.cleanup()

    def _seed_data(self):
        c = self.conn
        c.execute("insert into procedures(id,title,country) values('P-001','Test procedure','TR')")
        c.execute("insert into procedures(id,title,country) values('EUROHPC/2026/OP/0004','HPC infrastructure call','EU')")
        for i in range(167):
            pid = 'P-001' if i == 0 else f'P-{i:03d}'
            c.execute('insert or ignore into procedures(id) values(?)', (pid,))
            c.execute('insert into notices(id,procedure_id,published,form_type,source_url,raw_json) values(?,?,?,?,?,?)',
                      (f'N-{i:03d}', pid, '2026-01-01', 'competition', f'https://example.test/{i}', json.dumps({'title':'Tender '+str(i),'procedure-identifier':pid})))
        c.execute("insert into documents(id,procedure_id,source_url,pages,verification_status) values('doc-1','P-001','https://example.test/spec.pdf',12,'candidate')")
        c.execute("insert into requirements(id,procedure_id,document_id,page,original_text,target,mandatory_status,expression_json,verification_status) values('R-1','P-001','doc-1',3,'ISO 27001 gerekli','certification','mandatory','{\"op\":\"eq\",\"field\":\"iso27001\",\"value\":true}','candidate')")
        c.execute("insert into documents(id,procedure_id,source_url,pages,verification_status) values('doc-unlisted','EUROHPC/2026/OP/0004','https://example.test/eurohpc.pdf',42,'candidate')")
        c.execute("insert into requirements(id,procedure_id,document_id,page,original_text,target,mandatory_status,expression_json,verification_status) values('R-EUROHPC','EUROHPC/2026/OP/0004','doc-unlisted',8,'High performance computing capacity required','capability','mandatory','{\"op\":\"eq\",\"field\":\"hpc\",\"value\":true}','candidate')")
        c.execute("insert into chunks(id,document_id,page,strategy,parent_id,text) values('chunk-1','doc-1',3,'fixed','chunk-1','Tender text excerpt')")
        c.commit()

    def _frames(self):
        return ' '.join(' '.join(map(str, x.value.values.ravel())) for x in self.app.dataframe)

    def _click(self, label):
        button = next(b for b in self.app.button if b.label == label)
        button.click().run()

    def test_integrated_flow_profile_notice_requirements_scenario_question(self):
        self.assertIn('Akış', [r.value for r in self.app.radio])
        # Create a company.
        self.app.text_input[0].set_value('FlowCo')
        self.app.text_area[0].set_value('{"iso27001": {"value": true}}')
        self._click('Profil kaydet')
        self.assertFalse(self.app.exception, [x.message for x in self.app.exception])
        self.assertEqual(self.conn.execute("select count(*) from companies where id='FlowCo'").fetchone()[0], 1)
        self.assertEqual(self.conn.execute("select count(*) from companies where id='FlowCo'").fetchone()[0], 1)
        # Edit the prefilled existing profile.
        self.app.text_area[0].set_value('{"iso27001": {"value": false}}')
        self._click('Profil kaydet')
        self.assertIn('false', self.conn.execute("select profile_json from companies where id='FlowCo'").fetchone()[0])
        # The notice flow reports the full result set rather than hiding entries after 100.
        self.assertTrue(any('167 TED ilanı' in x.value and '167 / 167 prosedür gösteriliyor' in x.value for x in self.app.caption))
        # A procedure with a document and requirement but no notice remains selectable.
        choice = next(x for x in self.app.selectbox if x.label == 'Prosedür seçin')
        choice.select('Belgeli ve şartlı ihaleler · EUROHPC/2026/OP/0004 · HPC infrastructure call · 1 belge · 1 şart').run()
        self.assertEqual(self.app.session_state['flow_procedure_id'], 'EUROHPC/2026/OP/0004')
        self.assertTrue(any('High performance computing capacity required' in str(x.value) for x in self.app.dataframe))
        self.assertTrue(any('https://example.test/eurohpc.pdf' in str(x.value) for x in self.app.dataframe))
        # Search matches the procedure identifier even though no notice has it.
        next(x for x in self.app.text_input if x.label == 'İlanlarda ara').set_value('EUROHPC').run()
        choice = next(x for x in self.app.selectbox if x.label == 'Prosedür seçin')
        self.assertEqual(len(choice.options), 1)
        self.assertIn('EUROHPC/2026/OP/0004', choice.options[0])
        # Unknown result must be visible and remain unknown for an empty company profile.
        company_selector = next(x for x in self.app.selectbox if x.label == 'Profil seçin veya oluşturun')
        company_selector.select('FlowCo (temsili)').run()
        next(x for x in self.app.text_area if x.label == 'Şirket bilgileri JSON').set_value('{}')
        self._click('Profil kaydet')
        self.assertTrue(any('High performance computing capacity required' in str(x.value) for x in self.app.dataframe))
        # Scenario changes are saved and the comparison action calls the core engine.
        next(x for x in self.app.text_area if x.label == 'Varsayımsal değişiklik JSON').set_value('{"iso27001": {"value": true}}')
        next(x for x in self.app.button if x.label == 'Senaryoyu kaydet').click().run()
        self.assertEqual(self.conn.execute('select count(*) from scenarios').fetchone()[0], 1)
        next(x for x in self.app.multiselect if x.label == 'Karşılaştırılacak senaryolar').select('Senaryo 1').run()
        next(x for x in self.app.button if x.label == 'Karşılaştır senaryoları').click().run()
        self.assertTrue(any('Baseline' in str(x.value) for x in self.app.markdown))
        # With one scenario the combined result equals that scenario, so it is not shown twice.
        self.assertFalse(any('Combined scenario' in str(x.value) for x in self.app.markdown))
        self.assertTrue(any('Yeni karşılanan şartlar:' in str(x.value) for x in self.app.markdown))
        self.assertTrue(any('Seçilen prosedür' in str(x.value) for x in self.app.markdown))
        # Scoped question uses a mocked retriever and unavailable model path.
        self.app.text_input[-1].set_value('Kaynak nedir?')
        next(x for x in self.app.button if x.label == 'Kaynakları ara').click().run()
        self.assertTrue(any('Tender text excerpt' in x.value for x in self.app.text))
        self.assertTrue(any(x.key == 'flow_generate_answer' for x in self.app.checkbox))
        next(x for x in self.app.checkbox if x.key == 'flow_generate_answer').check().run()
        self.assertTrue(any(x.key == 'flow_generate' for x in self.app.button))
        next(x for x in self.app.button if x.key == 'flow_generate').click().run()
        self.assertTrue(any(x.value == 'Verified test answer' for x in self.app.markdown))
        self.assertTrue(any('doc-1 s.3' in x.value for x in self.app.success))
        self.patch_mocks[5].return_value = {
            'answer': 'Invented award winner', 'citations': [('doc-1', 3)],
            'valid_citations': [('doc-1', 3)], 'invalid_citations': [],
            'uncertainty': '', 'json_valid': True, 'insufficient': False,
            'unsupported': True, 'raw': '{}'}
        next(x for x in self.app.button if x.key == 'flow_generate').click().run()
        self.assertTrue(any('Kaynaklarda doğrulanamadı' in x.value for x in self.app.warning))
        self.assertFalse(any(x.value == 'Invented award winner' for x in self.app.markdown))
        # Editing a question invalidates the old evidence before another search.
        next(x for x in self.app.text_input if x.label == 'Sorunuz').set_value('Yeni soru?').run()
        self.assertNotIn('flow_hits', self.app.session_state)
        self.assertFalse(any(x.key == 'flow_generate' for x in self.app.button))
        self.assertEqual(self.patch_mocks[1].call_count, 1, 'schema seed runs once across Streamlit reruns')

    def test_form_inputs_turkish_labels_and_scenario_table(self):
        """Demo path from docs/DEMO.md with form fields instead of JSON."""
        c = self.conn
        expr = {'op': 'or', 'args': [
            {'op': 'gt', 'field': 'turnover_average', 'value': 650000, 'currency': 'EUR', 'window_years': 2},
            {'op': 'gt', 'field': 'turnover_latest_year', 'value': 650000, 'currency': 'EUR'}]}
        c.execute("insert into requirements(id,procedure_id,document_id,page,original_text,target,mandatory_status,expression_json,verification_status) values('R-TURN','EUROHPC/2026/OP/0004','doc-unlisted',17,'Average yearly turnover of the last two financial years above EUR 650,000, or the annual turnover of the latest financial year above EUR 650,000.','financial_turnover','mandatory',?, 'machine_extracted')", (json.dumps(expr),))
        c.commit()
        self.app.run()
        self.app.text_input[0].set_value('Demo SME')
        next(x for x in self.app.number_input if x.label == 'Ortalama yıllık ciro (son 2 yıl)').set_value(500000.0)
        next(x for x in self.app.number_input if x.label == 'Son yıl cirosu').set_value(600000.0)
        self._click('Profil kaydet')
        self.assertFalse(self.app.exception, [x.message for x in self.app.exception])
        saved = json.loads(c.execute("select profile_json from companies where id='Demo SME'").fetchone()[0])
        self.assertEqual(saved['turnover_latest_year'], {'value': 600000.0, 'currency': 'EUR'})
        next(x for x in self.app.text_input if x.label == 'İlanlarda ara').set_value('EUROHPC').run()
        self.assertEqual(self.app.session_state['flow_procedure_id'], 'EUROHPC/2026/OP/0004')
        frames = self._frames()
        self.assertIn('⚪ Bilinmiyor', frames)
        self.assertNotIn('not_satisfied', frames)
        self.assertTrue(any('insan onayından geçmedi' in str(x.value) for x in self.app.warning))
        self.assertTrue(any('ortalama yıllık ciro > 650.000 EUR (2 yıl) VEYA son yıl cirosu > 650.000 EUR' in str(x.value) for x in self.app.markdown))
        # Scenario through the form: latest-year turnover 700,000 EUR.
        next(x for x in self.app.text_input if x.label == 'Senaryo adı').set_value('Ciro artışı')
        next(x for x in self.app.number_input if x.key == 'flow_scenario_form_tlast').set_value(700000.0)
        next(x for x in self.app.button if x.label == 'Senaryoyu kaydet').click().run()
        self.assertFalse(self.app.exception, [x.message for x in self.app.exception])
        changes = json.loads(c.execute("select changes_json from scenarios where name='Ciro artışı'").fetchone()[0])
        self.assertEqual(changes, {'turnover_latest_year': {'value': 700000.0, 'currency': 'EUR'}})
        next(x for x in self.app.multiselect if x.label == 'Karşılaştırılacak senaryolar').select('Ciro artışı').run()
        next(x for x in self.app.button if x.label == 'Karşılaştır senaryoları').click().run()
        frames = self._frames()
        self.assertTrue(any('Ciro artışı · taslak hesap' in x.value.columns for x in self.app.dataframe))
        self.assertIn('İfade hesabı olumlu (doğrulanmadı)', frames)
        self.assertNotIn('🟢 Karşılanıyor ⬆', frames)
        # Changing the selection clears the previous comparison.
        next(x for x in self.app.multiselect if x.label == 'Karşılaştırılacak senaryolar').set_value([]).run()
        self.assertNotIn('flow_growth_outputs', self.app.session_state)
        # An empty scenario is refused instead of saved.
        next(x for x in self.app.text_input if x.label == 'Senaryo adı').set_value('Boş')
        next(x for x in self.app.number_input if x.key == 'flow_scenario_form_tlast').set_value(None)
        next(x for x in self.app.button if x.label == 'Senaryoyu kaydet').click().run()
        self.assertTrue(any('En az bir değişiklik' in x.value for x in self.app.error))


if __name__ == '__main__':
    unittest.main()
