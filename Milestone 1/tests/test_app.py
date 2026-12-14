"""Phase 6 tests: drive the Streamlit page with AppTest."""

import json
import unittest
from unittest import mock

import streamlit as st
from streamlit.testing.v1 import AppTest

from src import config
from src.catalog import get_catalog
from src.llm import LLMClient, LLMError
from src.recommender import FALLBACK_NOTE

APP = str(config.PROJECT_ROOT / "src" / "app.py")
HAS_DATA = config.DATA_PATH.exists()


def fresh_app() -> AppTest:
    st.cache_resource.clear()
    get_catalog.cache_clear()
    return AppTest.from_file(APP, default_timeout=60).run()


def submit(at, location="Banashankari", budget="medium", cuisine="Italian",
           rating=4.0, limit=5, extra="quick bite with friends"):
    at.selectbox[0].set_value(location)
    at.radio[0].set_value(budget)
    at.selectbox[1].set_value(cuisine)
    at.slider[0].set_value(rating)
    at.slider[1].set_value(limit)
    at.text_area[0].set_value(extra)
    at.button[0].click()
    return at.run()


def text_of(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption]
    parts += [e.value for kind in (at.info, at.warning, at.error) for e in kind]
    return "\n".join(str(p) for p in parts)


def model_reply(*ids):
    """Fake Groq output naming slate ids, with a markdown/LaTeX trap in the text."""
    return json.dumps({"summary": "Great *Italian* picks for $5 fans.",
                       "recommendations": [{"id": i, "explanation": f"Fits because {i}."}
                                           for i in ids]})


@unittest.skipUnless(HAS_DATA, "run python -m src.preprocess first")
class AppTests(unittest.TestCase):
    def test_initial_page(self):
        at = fresh_app()
        self.assertFalse(at.exception)
        self.assertEqual(at.selectbox[0].value, config.ANYWHERE_LABEL)
        self.assertEqual(at.radio[0].value, "medium")
        self.assertEqual(at.slider[0].value, 3.5)
        self.assertEqual(at.slider[1].value, 5)
        self.assertEqual(len(at.metric), 0)  # nothing rendered before submit

    def test_widget_change_does_not_call_model(self):  # U-01
        with mock.patch.object(LLMClient, "complete", side_effect=AssertionError) as fake:
            at = fresh_app()
            at.selectbox[0].set_value("Banashankari").run()
            at.slider[0].set_value(4.5).run()
            self.assertEqual(fake.call_count, 0)
            self.assertFalse(at.exception)

    def test_cards_render_catalog_numbers(self):
        with mock.patch.object(LLMClient, "complete", return_value=model_reply("c3", "c1")):
            at = submit(fresh_app())
        self.assertFalse(at.exception)
        page = text_of(at)
        self.assertIn("#### 1. Roving Feast", page)  # model order kept
        self.assertIn("#### 2. Onesta", page)
        self.assertIn("Showing 2 of 7", page)
        self.assertIn(r"Great \*Italian\* picks for \$5 fans\.", page)  # escaped (V-36)
        metrics = [(m.label, m.value) for m in at.metric]
        self.assertIn(("Rating", "★ 4.0"), metrics)
        self.assertIn(("Cost for two", "₹600"), metrics)  # Onesta, from the parquet

    def test_empty_state_names_constraints(self):  # U-05
        with mock.patch.object(LLMClient, "complete", side_effect=AssertionError) as fake:
            at = submit(fresh_app(), budget="low", rating=5.0)
        self.assertEqual(fake.call_count, 0)
        info = at.info[0].value
        for part in ("Banashankari", "Low", "₹0–400", "Italian", "5"):
            self.assertIn(part, info)
        self.assertEqual(len(at.metric), 0)

    def test_cuisine_dropdown(self):  # regression: dropdown stuck on Italian
        at = fresh_app()
        box = at.selectbox[1]
        self.assertEqual(box.options[0], config.ALL_CUISINES_LABEL)
        self.assertEqual(box.value, config.ALL_CUISINES_LABEL)       # default, not Italian
        self.assertEqual(len(box.options), len(get_catalog().cuisines) + 1)  # all 107 + All
        self.assertEqual(len(at.text_input), 0)  # no free-text box overriding the dropdown

    def test_dropdown_choice_is_used(self):
        with mock.patch.object(LLMClient, "complete", side_effect=LLMError("timeout", "t")):
            at = submit(fresh_app(), location=config.ANYWHERE_LABEL, cuisine="Chinese")
        for rec in at.session_state["response"].recommendations:
            self.assertIn("chinese", rec.cuisine.lower())

    def test_all_cuisines_ten_results(self):
        self.assertEqual(fresh_app().slider[1].max, 10)
        with mock.patch.object(LLMClient, "complete", side_effect=LLMError("timeout", "t")):
            at = submit(fresh_app(), cuisine=config.ALL_CUISINES_LABEL, limit=10)
        resp = at.session_state["response"]
        self.assertEqual(len(resp.recommendations), 10)
        self.assertGreater(resp.total_matches, 7)
        self.assertGreater(len({r.cuisine for r in resp.recommendations}), 1)

    def test_fallback_note(self):  # U-06
        with mock.patch.object(LLMClient, "complete", side_effect=LLMError("timeout", "t")):
            at = submit(fresh_app())
        self.assertEqual(at.warning[0].value, FALLBACK_NOTE)
        self.assertEqual(len(at.metric), 10)  # 5 cards x 2 metrics
        self.assertIn(r"rated 4\.6 from 2,604 votes", text_of(at))  # markdown-escaped source

    def test_unexpected_error_is_friendly(self):  # U-12
        with mock.patch("src.recommender.RecommendationService.recommend",
                        side_effect=RuntimeError("secret-ish detail")):
            at = submit(fresh_app())
        self.assertFalse(at.exception)
        page = text_of(at)
        self.assertIn("Something went wrong", page)
        self.assertNotIn("secret-ish", page)

    def test_key_never_on_page(self):  # U-12
        with mock.patch.object(LLMClient, "complete", return_value=model_reply("c1")):
            at = submit(fresh_app())
        if config.LLM_API_KEY:
            self.assertNotIn(config.LLM_API_KEY, text_of(at))
        self.assertNotIn("CANDIDATES", text_of(at))  # raw prompt stays off the page

    def test_missing_catalog(self):  # U-03
        with mock.patch.object(config, "DATA_PATH", config.PROJECT_ROOT / "data" / "missing.parquet"):
            at = fresh_app()
        get_catalog.cache_clear()
        st.cache_resource.clear()
        self.assertIn("python -m src.preprocess", at.code[0].value)
        self.assertEqual(len(at.selectbox), 0)  # form hidden


@unittest.skipUnless(HAS_DATA and config.LLM_API_KEY, "needs catalog and a Groq key")
class LiveAppExitCheck(unittest.TestCase):
    """Plan phase 6 exit check against live Groq."""

    def test_banashankari_italian_live(self):
        at = submit(fresh_app())
        self.assertFalse(at.exception)
        self.assertFalse(at.warning, "fell back instead of using Groq")
        metrics = at.metric
        self.assertTrue(2 <= len(metrics) <= 10)
        self.assertTrue(all(m.value.startswith(("★", "₹")) for m in metrics))


if __name__ == "__main__":
    unittest.main()
