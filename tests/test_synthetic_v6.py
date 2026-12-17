import json
import random
import unittest
from pathlib import Path

from finetune.schema import validate_target
from finetune.synthetic_v6 import FAMILIES, VALID_FAMILIES, build, make_clause, normalized

ROOT = Path(__file__).resolve().parents[1]


class SyntheticV6Tests(unittest.TestCase):
    def test_all_clause_styles_validate(self):
        for family in FAMILIES:
            for style in range(6):
                with self.subTest(family=family, style=style):
                    text, target = make_clause(family, random.Random(4), style)
                    self.assertTrue(text)
                    self.assertEqual(validate_target(target), [])

    def test_split_counts_and_isolation(self):
        data = build(ROOT / "data/finetune/v4")
        self.assertEqual((len(data["train"]), len(data["valid"])), (2500, 100))
        new = [r for r in data["train"] if r["metadata"]["v6_origin"] == "new_v6"]
        self.assertEqual(len(new), 1250)
        self.assertFalse({r["metadata"]["family"] for r in new} & VALID_FAMILIES)
        texts = lambda rows: {normalized(r["messages"][1]["content"]) for r in rows}
        self.assertFalse(texts(data["train"]) & texts(data["valid"]))
        self.assertTrue(all(not validate_target(json.loads(r["messages"][-1]["content"]))
                            for rows in data.values() for r in rows))


if __name__ == "__main__":
    unittest.main()
