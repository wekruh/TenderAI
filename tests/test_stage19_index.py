import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from app.stage19_index import build_index, iter_index, page_records


class IndexTests(unittest.TestCase):
    def test_exact_spans_and_fields(self):
        text = ("1. Scope\nTotal value (estimated)\n£100 excluding VAT\n"
                "£120 including VAT\n2.1. Requirements\nSupplier must provide evidence.\n"
                "Quality     60%")
        records = list(page_records(text, 2, {"document_id": "d", "procedure_id": "p"}))
        for r in records:
            self.assertEqual(r["quote"], text[r["start"]:r["end"]])
            self.assertEqual(r["review_status"], "unreviewed")
        field = next(r for r in records if r["kind"] == "field")
        self.assertIn("£120 including VAT", field["value"])
        self.assertTrue(any(r["kind"] == "eligibility" for r in records))
        self.assertTrue(any(r["kind"] == "weight" for r in records))
        row = next(r for r in records if r["kind"] == "table_row")
        self.assertEqual([c["text"] for c in row["cells"]], ["Quality", "60%"])

    def test_heading_state_and_unknown_boxes(self):
        state = {}
        list(page_records("1. Scope\n1.1. Detail", 1, {}, heading_state=state))
        records = list(page_records("Supplier must comply.", 2, {}, heading_state=state))
        self.assertEqual(records[-1]["heading"], "1.1. Detail")
        self.assertIsNone(records[-1]["bbox"])

    def test_box_is_enclosing_run_only(self):
        records = list(page_records("Procedure type: Open", 1, {},
                                    boxes=[("Procedure type: Open", [1, 2, 3, 4])]))
        self.assertEqual(records[-1]["bbox_kind"], "enclosing_text_run")
        self.assertEqual(records[-1]["bbox"], [1, 2, 3, 4])

    def test_plural_field_labels(self):
        text = ("Contract dates (estimated)\n1 May 2030 to 30 April 2031\n"
                "Contract locations\nNorth\nSubmission languages\nEnglish")
        fields = {r["label"]: r["value"] for r in page_records(text, 1, {})
                  if r["kind"] == "field"}
        self.assertEqual(fields["Contract dates (estimated)"], "1 May 2030 to 30 April 2031")
        self.assertEqual(fields["Contract locations"], "North")
        self.assertEqual(fields["Submission languages"], "English")

    @unittest.skipUnless(importlib.util.find_spec("pypdf"), "pypdf unavailable")
    def test_pdf_stream_and_scope(self):
        from pypdf import PdfWriter
        with tempfile.TemporaryDirectory() as tmp:
            pdf, idx = Path(tmp) / "a.pdf", Path(tmp) / "index.jsonl"
            writer = PdfWriter()
            writer.add_blank_page(width=200, height=200)
            writer.add_blank_page(width=200, height=200)
            writer.write(pdf)
            self.assertEqual(build_index(pdf, idx, document_id="d", procedure_id="p", version="v"), 2)
            records = list(iter_index(idx, procedure_id="p", version="v"))
            self.assertEqual([r["page"] for r in records], [1, 2])
            self.assertEqual(records[0]["sha256"], hashlib.sha256(pdf.read_bytes()).hexdigest())
            self.assertEqual(list(iter_index(idx, procedure_id="other")), [])
            with self.assertRaises(FileExistsError):
                build_index(pdf, idx, document_id="d", procedure_id="p")


if __name__ == "__main__":
    unittest.main()
