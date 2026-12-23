import json,pathlib,tempfile,unittest
from database.store import initialize,record_review,import_reviews
class ReviewExchangeTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.c=initialize(pathlib.Path(self.tmp.name)/'test.sqlite')
  self.addCleanup(self.c.close)
  self.c.execute("insert into review_candidates(id,document,page,original_text) values('one','doc.pdf',1,'Source')");self.c.commit()
 def item(self,**changes):
  item={'id':'one','document':'doc.pdf','page':1,'original_text':'Source','status':'approved','reviewer':'Alice','structured_json':json.dumps({'procedure_id':'p','target':'company','mandatory_status':'mandatory'}),'notes':''};return {**item,**changes}
 def test_import_and_duplicate(self):
  self.assertEqual(import_reviews(self.c,[self.item()])['imported'],1);self.assertEqual(import_reviews(self.c,[self.item()])['skipped'],1);self.assertEqual(self.c.execute('select count(*) from review_events').fetchone()[0],1)
 def test_conflict_does_not_override(self):
  record_review(self.c,'one','Bob','uncertain','{}','local');self.assertEqual(import_reviews(self.c,[self.item()])['conflicts'],1);self.assertEqual(self.c.execute('select reviewer from review_candidates').fetchone()[0],'Bob')
 def test_source_mismatch_and_invalid_reviewer(self):
  self.assertEqual(import_reviews(self.c,[self.item(original_text='other')])['conflicts'],1)
  with self.assertRaises(ValueError):import_reviews(self.c,[self.item(reviewer='')])
 def test_duplicates_fail_without_partial_changes(self):
  with self.assertRaises(ValueError):import_reviews(self.c,[self.item(),self.item()])
  self.assertEqual(self.c.execute('select count(*) from review_events').fetchone()[0],0)
