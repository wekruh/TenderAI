import unittest,tempfile,pathlib
from database.store import initialize,record_review
from core.ingestion.pipeline import fixed,sections
class Phase2(unittest.TestCase):
 def test_chunk_overlap(self):
  self.assertEqual(fixed('abcdefghij',5,2)[:3],['abcde','defgh','ghij'])
  with self.assertRaises(ValueError):fixed('a',5,5)
 def test_section(self):self.assertTrue(sections('alpha\n\nbeta',20))
 def test_review_persistence_and_audit(self):
  with tempfile.TemporaryDirectory() as d:
   c=initialize(pathlib.Path(d)/'db.sqlite');c.execute("insert into review_candidates(id,document,page,original_text) values('a','d',1,'x')");c.commit();record_review(c,'a','student','uncertain','{}','check');self.assertEqual(c.execute('select status from review_candidates').fetchone()[0],'uncertain');self.assertEqual(c.execute('select count(*) from review_events').fetchone()[0],1)
   with self.assertRaises(ValueError):record_review(c,'a','','approved','{}','')
   c.close()
if __name__=='__main__':unittest.main()
