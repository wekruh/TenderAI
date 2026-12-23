import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from app.stage19_index import page_records
from app.stage17_intent import rule_route
from scripts.stage20_guard import intent_input, validate_authorization
from scripts.stage20_replay import replay_case


class Stage20Tests(unittest.TestCase):
    def test_authorization_and_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            data = json.dumps([{"id": "q", "question": "What is the category?", "private": "omit"}])
            (work / "questions.json").write_text(data, encoding="utf8")
            digest = hashlib.sha256(data.encode()).hexdigest()
            validate_authorization("prepare", work, digest, False)
            with self.assertRaises(ValueError):
                validate_authorization("infer", work, digest, False)
            with self.assertRaises(ValueError):
                validate_authorization("infer", work, "wrong", True)
            validate_authorization("infer", work, digest, True)
            row = json.loads(intent_input(work).read_text(encoding="utf8"))
            self.assertEqual(set(row), {"id", "question"})

    def test_paired_replay(self):
        q = "What is the main procurement category?"
        scope = dict(document_id="d", procedure_id="p", lot_id=None, version="v")
        meta = dict(id="q", question=q, document="d.pdf", procedure="p")
        raw = dict(id="q", question=q, hybrid={"status": "answered", "answer": "Services"},
                   evidence=[])
        prep = dict(row=meta, hits=[], evidence=[], names={})
        text = "Main procurement category\nServices"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "index.jsonl"
            path.write_text("".join(json.dumps(r) + "\n" for r in page_records(text, 1, scope)),
                            encoding="utf8")
            entry = dict(scope=scope, path=str(path), pages={1: text.lower().replace("\n", " ")})
            intent = dict(question=q, intent=rule_route(q))
            result = replay_case(raw, prep, entry, intent)
            self.assertEqual(result["stage17"]["answer"], "Services")
            self.assertEqual(result["minilm"]["answer"], "Services")
            self.assertEqual(result["stage19"], result["stage17"])
            with self.assertRaises(ValueError):
                replay_case(raw, prep, entry, dict(intent, question="Mismatch"))


if __name__ == "__main__":
    unittest.main()
