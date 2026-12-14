"""Tests for the JSON API and static frontend."""

import json
import re
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from src import api, config
from src.catalog import get_catalog
from src.llm import LLMClient, LLMError

HAS_DATA = config.DATA_PATH.exists()
BODY = {"location": "Banashankari", "budget": "medium", "cuisine": "Italian",
        "min_rating": 4.0, "limit": 5, "additional_preferences": "quick bite"}


def reply(*ids):
    return json.dumps({"summary": "Good picks.",
                       "recommendations": [{"id": i, "explanation": f"Because {i}."} for i in ids]})


@unittest.skipUnless(HAS_DATA, "run python -m src.preprocess first")
class ApiTests(unittest.TestCase):
    def setUp(self):
        api.get_service.cache_clear()
        self.client = TestClient(api.app)

    def test_frontend_served(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        if api.FRONTEND_DIR == api.REACT_DIST:  # built React app
            self.assertIn('id="root"', page.text)
            assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', page.text)
            self.assertTrue(assets, "built index.html references no bundled assets")
        else:  # plain-JS fallback page
            self.assertIn('id="prefs"', page.text)
            assets = ["/app.js", "/styles.css"]
        for asset in assets:
            self.assertEqual(self.client.get(asset).status_code, 200, asset)

    def test_options(self):
        data = self.client.get("/api/options").json()
        self.assertEqual(len(data["locations"]), 93)
        self.assertIn("Italian", data["cuisines"])
        self.assertEqual([b["value"] for b in data["budgets"]], ["low", "medium", "high"])
        self.assertEqual(data["defaults"]["min_rating"], 3.5)
        self.assertEqual(data["limits"]["max_results"], 10)
        self.assertEqual(len(data["cuisines"]), 107)
        self.assertEqual((data["all_cuisines_label"], data["defaults"]["cuisine"]),
                         (config.ALL_CUISINES_LABEL, ""))

    def test_cuisine_select_not_datalist(self):  # regression: dropdown stuck on Italian
        # Guards the plain-JS page, which may not be the one served when a React build exists.
        page = (config.PROJECT_ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<select id="cuisine"', page)
        self.assertNotIn("<datalist", page)
        self.assertNotIn('list="cuisine', page)

    def test_all_cuisines_and_ten_results(self):
        ids = [f"c{i}" for i in range(1, 11)]
        with mock.patch.object(LLMClient, "complete", return_value=reply(*ids)):
            data = self.client.post("/api/recommend",
                                    json={**BODY, "cuisine": "", "limit": 10}).json()
        self.assertEqual(data["errors"], {})
        self.assertEqual(len(data["recommendations"]), 10)
        self.assertGreater(data["total_matches"], 7)  # more than the Italian-only 7
        self.assertGreater(len({r["cuisine"] for r in data["recommendations"]}), 1)

    def test_recommend_grounded(self):
        with mock.patch.object(LLMClient, "complete", return_value=reply("c3", "c1", "c99")):
            data = self.client.post("/api/recommend", json=BODY).json()
        self.assertFalse(data["used_fallback"])
        self.assertEqual([r["name"] for r in data["recommendations"]], ["Roving Feast", "Onesta"])
        self.assertEqual(data["recommendations"][1]["estimated_cost_for_two"], 600)
        self.assertEqual(data["total_matches"], 7)

    def test_anywhere_label_and_empty_string(self):
        for loc in ("", config.ANYWHERE_LABEL, None):
            with mock.patch.object(LLMClient, "complete", return_value=reply("c1")):
                data = self.client.post("/api/recommend", json={**BODY, "location": loc}).json()
            self.assertEqual(data["errors"], {}, loc)
            self.assertGreater(data["total_matches"], 7)

    def test_field_errors(self):
        data = self.client.post("/api/recommend",
                                json={**BODY, "budget": "cheap", "limit": 11, "cuisine": "Italian, Chinese"}).json()
        self.assertEqual(set(data["errors"]), {"budget", "limit", "cuisine"})

    def test_empty_and_fallback(self):
        with mock.patch.object(LLMClient, "complete", side_effect=AssertionError) as fake:
            data = self.client.post("/api/recommend", json={**BODY, "budget": "low"}).json()
        self.assertEqual((data["candidate_count"], fake.call_count), (0, 0))
        self.assertIn("Banashankari", data["message"])
        with mock.patch.object(LLMClient, "complete", side_effect=LLMError("timeout", "t")):
            data = self.client.post("/api/recommend", json=BODY).json()
        self.assertTrue(data["used_fallback"])
        self.assertEqual(len(data["recommendations"]), 5)

    def test_unexpected_error_hidden(self):
        with mock.patch("src.recommender.RecommendationService.recommend",
                        side_effect=RuntimeError("internal detail")):
            res = self.client.post("/api/recommend", json=BODY)
        self.assertEqual(res.status_code, 500)
        self.assertNotIn("internal detail", res.text)

    def test_missing_catalog_is_503(self):
        api.get_service.cache_clear()
        get_catalog.cache_clear()
        with mock.patch.object(config, "DATA_PATH", config.PROJECT_ROOT / "data" / "nope.parquet"):
            res = self.client.get("/api/options")
        get_catalog.cache_clear()
        api.get_service.cache_clear()
        self.assertEqual(res.status_code, 503)
        self.assertIn("python -m src.preprocess", res.json()["detail"])


if __name__ == "__main__":
    unittest.main()
