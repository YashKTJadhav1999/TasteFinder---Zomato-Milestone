"""Phase 5 tests: RecommendationService branches with a fake model."""

import json
import unittest
from dataclasses import replace

import pandas as pd

from src.catalog import Catalog
from src.llm import LLMClient, LLMError
from src.models import Preferences
from src.recommender import FALLBACK_NOTE, RecommendationService
from src.validate import ModelOutputError


def row(name, location="Banashankari", votes=100, **kw):
    base = dict(name=name, location=location, cuisines="Pizza, Italian", rating=4.2,
                votes=votes, approx_cost_for_two=600, rest_type="Cafe", listed_in_type="Cafes",
                dish_liked="Pasta", online_order=True, book_table=False)
    base.update(kw)
    return base


def catalog():
    df = pd.DataFrame([row(f"R{i}", votes=1000 - i * 10) for i in range(8)])
    df["approx_cost_for_two"] = df["approx_cost_for_two"].astype("Int64")
    return Catalog(df)


PREFS = Preferences(location="Banashankari", budget="medium", cuisine="Italian",
                    min_rating=4.0, limit=3)


class FakeLLM:
    def __init__(self, outcome):
        self.outcome = outcome
        self.calls = 0

    def complete(self, system, user):
        self.calls += 1
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self.outcome


def picks(*ids, summary="Nice set."):
    return json.dumps({"summary": summary, "recommendations": [
        {"id": i, "name": "", "explanation": f"Why {i}"} for i in ids]})


class ServiceTests(unittest.TestCase):
    def run_with(self, outcome, prefs=PREFS):
        llm = FakeLLM(outcome)
        return RecommendationService(catalog(), llm=llm).recommend(prefs), llm

    def assert_fallback(self, resp):
        self.assertTrue(resp.used_fallback)
        self.assertEqual(resp.message, FALLBACK_NOTE)
        self.assertEqual([r.name for r in resp.recommendations], ["R0", "R1", "R2"])  # score order
        self.assertTrue(all("rated 4.2" in r.explanation for r in resp.recommendations))

    def test_happy_path(self):
        resp, llm = self.run_with(picks("c3", "c1"))
        self.assertFalse(resp.used_fallback)
        self.assertEqual([r.name for r in resp.recommendations], ["R2", "R0"])  # model order
        self.assertEqual(resp.summary, "Nice set.")
        self.assertEqual((resp.candidate_count, resp.total_matches), (8, 8))
        self.assertEqual(resp.recommendations[0].estimated_cost_for_two, 600)

    def test_validation_error_no_scan_no_call(self):  # S-01
        resp, llm = self.run_with(picks("c1"), replace(PREFS, budget="cheap"))
        self.assertIn("budget", resp.errors)
        self.assertEqual((llm.calls, resp.recommendations), (0, []))

    def test_empty_slate_no_call(self):  # S-02
        resp, llm = self.run_with(picks("c1"), replace(PREFS, cuisine="Thai"))
        self.assertEqual((resp.candidate_count, llm.calls), (0, 0))
        self.assertIn("Thai", resp.message)
        self.assertIn("Medium", resp.message)
        self.assertFalse(resp.used_fallback)

    def test_fallbacks(self):  # S-03, S-04, S-06, V-08, V-11
        for outcome in [LLMError("timeout", "t"), LLMError("auth", "a"),
                        "not json", json.dumps({"summary": "x"}), picks(),
                        picks("c99"), RuntimeError("boom"), ModelOutputError("bad")]:
            with self.subTest(outcome=repr(outcome)[:40]):
                resp, llm = self.run_with(outcome)
                self.assert_fallback(resp)
                self.assertEqual(llm.calls, 1)

    def test_partial_grounding_is_not_fallback(self):  # S-05
        resp, _ = self.run_with(picks("c2", "c99", "c2"))
        self.assertFalse(resp.used_fallback)
        self.assertEqual([r.name for r in resp.recommendations], ["R1"])

    def test_no_key_fallback(self):  # L-01 through the real client
        resp = RecommendationService(catalog(), llm=LLMClient(api_key="")).recommend(PREFS)
        self.assert_fallback(resp)

    def test_fallback_with_small_slate(self):  # S-09
        resp, _ = self.run_with(LLMError("timeout", "t"), replace(PREFS, limit=5, location=None))
        self.assertEqual(len(resp.recommendations), 5)
        df = pd.DataFrame([row("Solo")])
        df["approx_cost_for_two"] = df["approx_cost_for_two"].astype("Int64")
        small = RecommendationService(Catalog(df), llm=FakeLLM(LLMError("timeout", "t")))
        self.assertEqual(len(small.recommend(PREFS).recommendations), 1)


if __name__ == "__main__":
    unittest.main()
