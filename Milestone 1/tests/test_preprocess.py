"""Offline tests for the preprocessing helpers. Run: python -m unittest discover tests"""

import unittest

import pandas as pd

from src.preprocess import (
    clean_frame,
    clean_list,
    parse_bool,
    parse_cost,
    parse_rating,
    repair_mojibake,
)

JUNK = "�\x83�\x83�\x82�\x83�\x82�\x82"


class ParserTests(unittest.TestCase):
    def test_rating(self):  # edge cases D-10 to D-15
        self.assertEqual(parse_rating("4.1/5"), 4.1)
        self.assertEqual(parse_rating("4.1 /5"), 4.1)
        self.assertEqual(parse_rating(" 3.8 "), 3.8)
        for raw in ["NEW", "new", "-", "", None, "6/5", "abc"]:
            self.assertIsNone(parse_rating(raw), raw)

    def test_cost(self):  # edge cases D-20 to D-23
        self.assertEqual(parse_cost("1,200"), 1200)
        self.assertEqual(parse_cost("300.0"), 300)
        self.assertEqual(parse_cost("₹500"), 500)
        for raw in [None, float("nan"), "", "abc", "0"]:
            self.assertIsNone(parse_cost(raw), raw)

    def test_bool_and_list(self):
        self.assertTrue(parse_bool(" yes "))
        self.assertFalse(parse_bool("No"))
        self.assertFalse(parse_bool(None))
        self.assertEqual(clean_list("North Indian,  Chinese ,"), "North Indian, Chinese")

    def test_mojibake(self):  # edge case D-31
        self.assertEqual(repair_mojibake(f"Caf{JUNK}©"), ("Café", True))
        self.assertEqual(repair_mojibake(f"Pi{JUNK}±ata"), ("Piñata", True))
        self.assertEqual(repair_mojibake("Onesta"), ("Onesta", True))
        ambiguous = f"Bar{JUNK}\x92s"
        self.assertEqual(repair_mojibake(ambiguous), (ambiguous, False))


class CleanFrameTests(unittest.TestCase):
    def _row(self, **kw):
        base = {
            "url": "u", "address": "a", "phone": "p", "listed_in(city)": "c",
            "name": "Onesta", "location": "Banashankari", "cuisines": "Pizza, Cafe, Italian",
            "rate": "4.6/5", "votes": 2556, "approx_cost(for two people)": "600",
            "rest_type": "Casual Dining, Cafe", "listed_in(type)": "Cafes",
            "dish_liked": "Pasta", "online_order": "Yes", "book_table": "Yes",
        }
        base.update(kw)
        return base

    def test_dedupe_and_columns(self):  # edge cases D-40 to D-47
        raw = pd.DataFrame([
            self._row(),
            self._row(**{"listed_in(type)": "Delivery", "name": " onesta "}),
            self._row(location="JP Nagar", votes=4381),            # chain branch kept
            self._row(votes=10, dish_liked="Pasta, Pizza, Salad"),  # fewer votes: loses
            self._row(location=None),                               # dropped
        ])
        df, stats = clean_frame(raw)
        self.assertEqual(len(df), 2)
        self.assertNotIn("address", df.columns)
        bsk = df[df.location == "Banashankari"].iloc[0]
        self.assertEqual(bsk["votes"], 2556)
        self.assertEqual(bsk["rating"], 4.6)
        self.assertEqual(bsk["approx_cost_for_two"], 600)
        self.assertEqual(bsk["listed_in_type"], "Cafes, Delivery")
        self.assertTrue(bsk["online_order"])
        self.assertEqual(stats["rows_dropped_missing_name_or_location"], 1)

    def test_missing_column_fails(self):  # edge case D-02
        with self.assertRaises(ValueError):
            clean_frame(pd.DataFrame([{"name": "x"}]))


if __name__ == "__main__":
    unittest.main()
