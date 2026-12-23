import unittest

from app.stage19_geometry import page_geometry


class Table:
    bbox = (0, 0, 100, 30)
    class Row:
        cells = [(0, 0, 50, 30), None]
    rows = [Row()]

    def extract(self):
        return [["Quality", None]]


class Page:
    width, height = 100, 100

    def extract_words(self):
        return [dict(text="Quality", x0=1, top=2, x1=30, bottom=12)]

    def find_tables(self, settings):
        self.settings = settings
        return [Table()]


class GeometryTests(unittest.TestCase):
    def test_preserves_geometry_and_missing_cells(self):
        page = Page()
        result = page_geometry(page, 3, {"document_id": "doc"}, "text")
        self.assertEqual(result["words"][0]["bbox"], [1, 2, 30, 12])
        self.assertIsNone(result["tables"][0]["rows"][0]["cells"][1]["bbox"])
        self.assertEqual(page.settings["vertical_strategy"], "text")
        self.assertEqual(result["review_status"], "unreviewed")

    def test_unknown_strategy_fails(self):
        with self.assertRaises(ValueError):
            page_geometry(Page(), 1, {}, "unknown")


if __name__ == "__main__":
    unittest.main()
