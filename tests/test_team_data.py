import json,pathlib,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class TeamDataTests(unittest.TestCase):
 def test_snapshot_is_public_ted_notices(self):
  notices=json.loads((ROOT/'data/samples/ted_notices.json').read_text());ids=[n['publication-number'] for n in notices]
  self.assertEqual(len(notices),300);self.assertEqual(len(set(ids)),300);self.assertTrue(all(n.get('publication-date','').startswith(('2024','2025','2026')) for n in notices))
 def test_document_manifest_has_safe_unique_paths_and_hashes(self):
  entries=json.loads((ROOT/'docs/SOURCE_DOCUMENTS.json').read_text());self.assertEqual(len(entries),9);self.assertEqual(len({x['path'] for x in entries}),9)
  for x in entries:
   self.assertTrue(x['url'].startswith('https://'));self.assertRegex(x['sha256'],r'^[0-9a-f]{64}$');self.assertFalse(pathlib.PurePath(x['path']).is_absolute());self.assertNotIn('..',pathlib.PurePath(x['path']).parts)
if __name__=='__main__':unittest.main()
