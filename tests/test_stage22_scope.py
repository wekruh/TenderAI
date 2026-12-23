import unittest

from app.stage22_scope import ScopeIndex

META = dict(document_id="doc", procedure_id="proc", lot_id=None, version="v1", sha256="sha")


def page(n, text, **kw):
    return dict(META, kind="page", page=n, text=text, **kw)


class ScopeTests(unittest.TestCase):
    def test_roles_cannot_swap(self):
        index = ScopeIndex.from_records([page(1, "Buyer reference: B-123\nSupplier reference: S-456")])
        buyer = index.query("What is the buyer reference?", META)["candidates"][0]
        supplier = index.query("What is the supplier reference?", META)["candidates"][0]
        self.assertEqual(buyer["value"], "B-123")
        self.assertEqual(supplier["value"], "S-456")
        self.assertFalse(index.accept(buyer, "What is the supplier reference?", META))

    def test_buyer_and_successful_supplier_are_distinct(self):
        index = ScopeIndex([page(1, "Buyer name: Council\nSuccessful supplier: Ltd Company")])
        buyer = index.query("Who is the buyer name?", META)["candidates"][0]
        supplier = index.query("Who is the successful supplier?", META)["candidates"][0]
        self.assertEqual(buyer["value"], "Council")
        self.assertEqual(supplier["value"], "Ltd Company")
        self.assertFalse(index.accept(buyer, "Who is the successful supplier?", META))

    def test_lot_transition_across_pages(self):
        index = ScopeIndex([page(1, "Total value (estimated): £100\nLot 1: North\n"
                                  "Total value (estimated): £40"),
                            page(2, "Total value (estimated): £60\nLot 2: South\n"
                                    "Total value (estimated): £70")])
        q = "What is the estimated contract value?"
        self.assertEqual(index.query(q, META)["candidates"][0]["value"], "£100")
        lot = dict(META, lot_id="2")
        candidate = index.query(q, lot)["candidates"][0]
        self.assertEqual(candidate["value"], "£70")
        self.assertEqual(candidate["sources"][0]["lot_source"]["quote"], "Lot 2: South")
        self.assertEqual(index.query("What is the estimated value for lot 2?", META)
                         ["candidates"][0]["value"], "£70")
        self.assertFalse(index.query("What is the estimated value for lot 1?", lot)["candidates"])

    def test_cross_page_and_exact_spans(self):
        first, second = "Other text\nTotal value (estimated)", "£100 excluding VAT\n£120 including VAT"
        index = ScopeIndex([page(1, first), page(2, second)])
        q = "What is the estimated contract value including and excluding VAT?"
        candidate = index.query(q, META)["candidates"][0]
        self.assertEqual(len(candidate["sources"]), 2)
        for src in candidate["sources"]:
            text = {1: first, 2: second}[src["page"]]
            self.assertEqual(src["quote"], text[src["start"]:src["end"]])
        self.assertFalse(index.query(q, META, cross_page=False)["candidates"])
        self.assertFalse(index.accept(candidate, q, META, cross_page=False))
        q2 = "What estimated contract values are given excluding and including VAT?"
        self.assertEqual(index.query(q2, META)["candidates"][0]["value"],
                         "£100 excluding VAT\n£120 including VAT")
        self.assertTrue(index.bind_source(candidate["sources"][1], META))
        self.assertFalse(index.bind_source(dict(candidate["sources"][1], quote="£999"), META))

    def test_reject_mixed_roles_and_untyped_continuation(self):
        index = ScopeIndex([page(1, "Buyer name: Council\nSupplier reference: S-123\n"
                                  "Total value (estimated)\nThis is a published notice on Find a Tender\n"
                                  "£200 including VAT\nTender submission deadline\nUnknown")])
        self.assertFalse(index.query("What are the buyer name and supplier reference?", META)["candidates"])
        self.assertFalse(index.query("What is the estimated contract value?", META)["candidates"])
        self.assertFalse(index.query("When is the tender submission deadline?", META)["candidates"])

    def test_incomplete_suitability_and_criteria(self):
        index = ScopeIndex([page(1, "Particular suitability\nSME\nAward criteria\nName Description Weighting")])
        self.assertFalse(index.query("Which enterprise categories are suitable?", META)["candidates"])
        self.assertFalse(index.query("What are the award criteria and weightings?", META)["candidates"])
        both = ScopeIndex([page(1, "Particular suitability\nSME"),
                           page(2, "VCSE")])
        q = "Which enterprise categories are suitable?"
        self.assertEqual(len(both.query(q, META)["candidates"][0]["sources"]), 2)
        self.assertFalse(both.query(q, META, cross_page=False)["candidates"])

    def test_estimate_award_vat_and_version(self):
        index = ScopeIndex([page(1, "Total value (estimated): £100 excluding VAT\n"
                                  "Total value (awarded): £80 including VAT")])
        self.assertFalse(index.query("What is the estimated value including VAT?", META)["candidates"])
        award = index.query("What is the awarded value including VAT?", META)["candidates"][0]
        self.assertEqual(award["value"], "£80 including VAT")
        self.assertFalse(index.accept(award, "What is the awarded value including VAT?",
                                      dict(META, version="v2")))
        self.assertFalse(index.query("What is the actual value?", META)["candidates"])

    def test_conflicting_pages_rejected(self):
        with self.assertRaises(ValueError):
            ScopeIndex([page(1, "A"), page(1, "B")])

    def test_section_boundary_blocks_cross_page_join(self):
        index = ScopeIndex([page(1, "Total value (estimated)"),
                            page(2, "2.1.1 Scope\n£100")])
        self.assertFalse(index.query("What is the estimated value?", META)["candidates"])

    def test_only_verified_next_page_header_allows_vat_join(self):
        first = "Total value (estimated)\n£100 excluding VAT"
        q = "What is the estimated value excluding and including VAT?"
        good = ScopeIndex([page(1, first), page(2, "Page 2 to 9\n£120 including VAT")])
        candidate = good.query(q, META)["candidates"][0]
        self.assertEqual([s["page"] for s in candidate["sources"]], [1, 2])
        for second in ("Page 3 to 9\n£120 including VAT",
                       "Page 2 to 9\nContract dates (estimated)\n£120 including VAT",
                       "Page 2 to 9\nLot 1: North\n£120 including VAT",
                       "Page 2 to 9\n£120 excluding VAT"):
            self.assertFalse(ScopeIndex([page(1, first), page(2, second)]).query(q, META)["candidates"])

    def test_named_lots_never_fall_back_to_global(self):
        text = ("Total value (estimated): £100\nLot 1: Music Materials\n"
                "Total value (estimated): £40\nLot 2: Books\nTotal value (estimated): £60")
        index = ScopeIndex([page(1, text)])
        q = "What is the estimated value for the Music Materials lot?"
        self.assertEqual(index.query(q, META)["candidates"][0]["value"], "£40")
        self.assertEqual(index.query("What is the estimated value for the Unknown lot?", META)["reason"],
                         "unresolved_named_lot")
        dup = ScopeIndex([page(1, text.replace("Books", "Music Materials"))])
        self.assertEqual(dup.query(q, META)["reason"], "ambiguous_named_lot")

    def test_named_lot_heading_separators_and_duplicate_titles(self):
        text = ("Total value (estimated): £100\nLot 1. Stationery\n"
                "Total value (estimated): £30\nLot 2: Works\n"
                "Total value (estimated): £40")
        q = "What is the estimated value for the Works lot?"
        index = ScopeIndex([page(1, text)])
        self.assertEqual(index.query(q, META)["candidates"][0]["value"], "£40")
        duplicate = ScopeIndex([page(1, text.replace("Stationery", "Works"))])
        self.assertEqual(duplicate.query(q, META)["reason"], "ambiguous_named_lot")


if __name__ == "__main__":
    unittest.main()
