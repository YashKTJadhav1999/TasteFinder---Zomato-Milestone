"""Phase 3 tests: validation, hard filters, scoring. Run: python -m unittest discover tests"""

import unittest
from dataclasses import replace

import pandas as pd

from src import config
from src.catalog import Catalog, CatalogError
from src.filters import build_slate, describe_constraints, validate_preferences
from src.models import Preferences


def row(name, location="Banashankari", cuisines="Italian", rating=4.2, votes=100,
        cost=600, **kw):
    base = dict(name=name, location=location, cuisines=cuisines, rating=rating,
                votes=votes, approx_cost_for_two=cost, rest_type="Cafe",
                listed_in_type="Cafes", dish_liked=None, online_order=True,
                book_table=False)
    base.update(kw)
    return base


def make_catalog(rows):
    df = pd.DataFrame(rows)
    df["approx_cost_for_two"] = df["approx_cost_for_two"].astype("Int64")
    df["rating"] = df["rating"].astype("float64")
    return Catalog(df)


BASE = Preferences(location="Banashankari", budget="medium", cuisine="Italian",
                   min_rating=4.0, limit=5)


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.cat = make_catalog([row("A")])

    def errors(self, **changes):
        return validate_preferences(replace(BASE, **changes), self.cat)[1]

    def test_valid_and_normalized(self):
        prefs, errors = validate_preferences(
            replace(BASE, budget=" Medium ", cuisine="  italian ", min_rating=4), self.cat)
        self.assertEqual(errors, {})
        self.assertEqual((prefs.budget, prefs.cuisine, prefs.min_rating), ("medium", "italian", 4.0))

    def test_anywhere(self):  # P-01
        for value in (None, "", config.ANYWHERE_LABEL):
            prefs, errors = validate_preferences(replace(BASE, location=value), self.cat)
            self.assertEqual(errors, {})
            self.assertIsNone(prefs.location)

    def test_field_errors(self):
        cases = {
            "location": ["Delhi", "Koramangala"],                         # P-02, P-03
            "budget": ["cheap", "", None],                                # P-12
            "cuisine": ["Italian, Chinese"],                              # P-23
            "min_rating": [-0.1, 5.1, float("nan"), float("inf"), "4", True],  # P-32
            "limit": [0, 11, -1, 2.5, True, "3"],                         # P-41
            "additional_preferences": ["x" * 501],                        # P-51
        }
        for field_name, values in cases.items():
            for value in values:
                with self.subTest(field=field_name, value=value):
                    self.assertIn(field_name, self.errors(**{field_name: value}))

    def test_boundaries_accepted(self):  # P-30, P-31, P-40
        for changes in ({"min_rating": 0}, {"min_rating": 5}, {"limit": 1}, {"limit": 10},
                        {"limit": 3.0}):
            with self.subTest(**changes):
                self.assertEqual(self.errors(**changes), {})

    def test_invalid_never_scans(self):  # F-20
        result = build_slate(replace(BASE, budget="cheap"), self.cat)
        self.assertFalse(result.ok)
        self.assertIsNone(result.preferences)
        self.assertEqual(result.candidates, [])


class FilterTests(unittest.TestCase):
    def slate(self, rows, **changes):
        return build_slate(replace(BASE, **changes), make_catalog(rows))

    def test_budget_edges(self):  # F-01 to F-06
        rows = [row(f"r{c}", cost=c) for c in (40, 400, 401, 800, 801, 6000)]
        rows.append(row("null-cost", cost=None))
        got = {b: sorted(c.approx_cost_for_two for c in self.slate(rows, budget=b).candidates)
               for b in ("low", "medium", "high")}
        self.assertEqual(got, {"low": [40, 400], "medium": [401, 800], "high": [801, 6000]})

    def test_cuisine_token_match(self):  # F-17, P-21, P-25, P-26
        rows = [row("multi", cuisines="Cafe, Mexican, Italian"),
                row("north", cuisines="North Indian"),
                row("plain", cuisines="Indian"),
                row("none", cuisines=None)]
        self.assertEqual([c.name for c in self.slate(rows, cuisine="ITALIAN").candidates], ["multi"])
        self.assertEqual([c.name for c in self.slate(rows, cuisine="Indian").candidates], ["plain"])
        self.assertEqual(self.slate(rows, cuisine=".*").candidates, [])

    def test_rating_and_location(self):  # P-30, F-18
        rows = [row("ok", rating=4.0), row("low", rating=3.9), row("new", rating=None),
                row("elsewhere", location="JP Nagar")]
        self.assertEqual([c.name for c in self.slate(rows).candidates], ["ok"])
        names = {c.name for c in self.slate(rows, min_rating=0, location=None).candidates}
        self.assertEqual(names, {"ok", "low", "elsewhere"})  # null rating still excluded

    def test_scoring_ties_and_cut(self):  # F-13, F-14, F-15
        rows = [row(f"r{i:02d}", votes=i * 10) for i in range(20)]
        rows += [row("zero-a", rating=4.9, votes=0), row("zero-b", rating=4.9, votes=0)]
        result = self.slate(rows)
        self.assertEqual(result.total_matches, 22)
        self.assertEqual(len(result.candidates), config.SLATE_SIZE)
        scores = [c.score for c in result.candidates]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(result.candidates[0].name, "r19")
        self.assertEqual([c.id for c in result.candidates[:3]], ["c1", "c2", "c3"])
        tied = self.slate([row("b", votes=0), row("a", votes=0)])
        self.assertEqual([c.name for c in tied.candidates], ["a", "b"])  # name breaks ties

    def test_anywhere_keeps_best_branch_per_chain(self):  # F-21
        rows = [row("Onesta", location="BTM", votes=900), row("onesta", votes=50),
                row("Onesta", location="HSR", votes=500), row("Vinny's", votes=100)]
        anywhere = self.slate(rows, location=None)
        self.assertEqual([(c.name, c.location) for c in anywhere.candidates],
                         [("Onesta", "BTM"), ("Vinny's", "Banashankari")])
        self.assertEqual(anywhere.total_matches, 2)
        local = self.slate(rows)  # a neighborhood search is unaffected
        self.assertEqual({c.name for c in local.candidates}, {"onesta", "Vinny's"})

    def test_cuisine_optional(self):  # P-20: empty, None, or "All cuisines" -> no filter
        rows = [row("it", cuisines="Italian"), row("cn", cuisines="Chinese"), row("none", cuisines=None)]
        for value in ("", "   ", None, config.ALL_CUISINES_LABEL, "all cuisines"):
            with self.subTest(value=value):
                result = self.slate(rows, cuisine=value)
                self.assertTrue(result.ok)
                self.assertIsNone(result.preferences.cuisine)
                self.assertEqual({c.name for c in result.candidates}, {"it", "cn", "none"})
        prefs, _ = validate_preferences(replace(BASE, cuisine=None), make_catalog(rows))
        self.assertIn(config.ALL_CUISINES_LABEL, describe_constraints(prefs))

    def test_fewer_than_limit_and_empty(self):  # F-10, F-11
        self.assertEqual(len(self.slate([row("one")]).candidates), 1)
        empty = self.slate([row("one")], cuisine="Thai")
        self.assertTrue(empty.ok)
        self.assertEqual((empty.candidates, empty.total_matches), ([], 0))

    def test_candidate_types_are_plain_python(self):  # PR-04
        c = self.slate([row("a")]).candidates[0]
        self.assertIs(type(c.votes), int)
        self.assertIs(type(c.approx_cost_for_two), int)
        self.assertIs(type(c.rating), float)
        self.assertIsNone(c.dish_liked)

    def test_describe_constraints(self):
        prefs, _ = validate_preferences(BASE, make_catalog([row("a")]))
        text = describe_constraints(prefs)
        for part in ("Banashankari", "Medium", "Italian", "4"):
            self.assertIn(part, text)


class CatalogTests(unittest.TestCase):
    def test_lookups(self):  # C-09
        cat = make_catalog([row("a", cuisines="Cafe, Italian"), row("b", location="BTM",
                                                                     cuisines="cafe")])
        self.assertEqual(cat.locations, ["Banashankari", "BTM"])
        self.assertEqual(cat.cuisines, ["Cafe", "Italian"])

    def test_bad_catalogs(self):  # C-01, C-03, C-04
        with self.assertRaises(CatalogError):
            Catalog.load(config.PROJECT_ROOT / "data" / "nope.parquet")
        with self.assertRaises(CatalogError):
            Catalog(pd.DataFrame([{"name": "x"}]))
        with self.assertRaises(CatalogError):
            Catalog(make_catalog([row("a")]).df.iloc[0:0].drop(columns="_cuisine_keys"))


@unittest.skipUnless(config.DATA_PATH.exists(), "run python -m src.preprocess first")
class Phase3ExitCheck(unittest.TestCase):
    """The exit check from implementation-plan.md, against the real catalog."""

    @classmethod
    def setUpClass(cls):
        cls.cat = Catalog.load()

    def test_illustrative_request(self):
        result = build_slate(BASE, self.cat)
        self.assertTrue(result.ok)
        self.assertTrue(0 < len(result.candidates) <= config.SLATE_SIZE)
        for c in result.candidates:
            self.assertEqual(c.location, "Banashankari")
            self.assertIn("italian", [t.strip().lower() for t in c.cuisines.split(",")])
            self.assertGreaterEqual(c.rating, 4.0)
            self.assertTrue(401 <= c.approx_cost_for_two <= 800)
        scores = [c.score for c in result.candidates]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_impossible_requests_return_nothing(self):
        self.assertEqual(build_slate(replace(BASE, min_rating=5.0, budget="low"),
                                     self.cat).candidates, [])
        served = {t for v in self.cat.df.loc[self.cat.df.location == "Banashankari",
                                               "cuisines"].dropna() for t in v.split(", ")}
        missing = next(c for c in self.cat.cuisines if c not in served)
        result = build_slate(replace(BASE, cuisine=missing, min_rating=0), self.cat)
        self.assertTrue(result.ok)
        self.assertEqual(result.candidates, [])

    def test_anywhere_is_capped(self):  # F-16
        result = build_slate(replace(BASE, location=None, cuisine="North Indian",
                                     budget="high"), self.cat)
        self.assertEqual(len(result.candidates), config.SLATE_SIZE)
        self.assertGreater(len({c.location for c in result.candidates}), 1)
        self.assertTrue(all(c.approx_cost_for_two >= 801 for c in result.candidates))


if __name__ == "__main__":
    unittest.main()
