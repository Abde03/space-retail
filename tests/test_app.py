"""Every page of the app opens in both languages. English comes first."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from space_retail import session
from space_retail.insights import generate
from space_retail.analytics import Analysis
from space_retail.lang import pct, points, secs, set_lang
from space_retail.simulate import simulate_store

APP = str(Path(__file__).resolve().parent.parent / "app.py")
FRENCH = "éèêàçÉ«"


@pytest.fixture(autouse=True)
def no_local_sessions(tmp_path, monkeypatch):
    monkeypatch.setattr(session, "SESSIONS_DIR", tmp_path)  # never read the user's own videos
    yield
    set_lang("en")


def app(lang=None):
    at = AppTest.from_file(APP, default_timeout=60)
    if lang:
        at.query_params["lang"] = lang
        set_lang(lang)  # AppTest formats widget labels out here, not in the app
    return at.run()


def words(at):
    kinds = ("title", "subheader", "markdown", "caption", "info", "warning", "error")
    texts = [e.value for k in kinds for e in getattr(at, k)]
    texts += [w.label for k in ("selectbox", "slider", "metric", "tabs", "expander") for w in getattr(at, k)]
    return " | ".join(texts)


def test_dashboard_is_english_by_default_and_switches_to_french():
    at = app()
    assert not at.exception and at.title[0].value == "Simulated store"
    assert "Toiletries: cold spot" in words(at)
    assert not set(words(at).replace("Language / Langue", "")) & set(FRENCH)
    at.selectbox(key="lang").set_value("fr").run()
    assert not at.exception and at.title[0].value == "Magasin simulé"
    assert "Hygiène : zone froide" in words(at)


def test_a_link_can_ask_for_french():
    assert app("fr").title[0].value == "Magasin simulé"
    assert app("xx").title[0].value == "Simulated store"


@pytest.mark.parametrize("lang, title, change", [
    ("en", "Before and after", "Toiletries: more people go there"),
    ("fr", "Avant et après", "Hygiène : plus de clients y passent")])
def test_comparison_page(lang, title, change):
    at = app(lang)
    at = page(at, "compare")
    assert not at.exception and at.title[0].value == title
    assert change in words(at)
    at.selectbox(key="compare-after").set_value("demo").run()
    assert not at.exception and len(at.metric) == 0


def page(at, name):
    """AppTest cannot follow st.Page functions by path, so ask by the page's hash."""
    from streamlit.util import calc_hash
    at._page_hash = calc_hash(name)
    return at.run()


def test_new_analysis_page():
    at = page(app(), "new")
    assert not at.exception and at.title[0].value == "New analysis"


def test_numbers_follow_the_language():
    assert (pct(.5), secs(150), points(.05), points(-.12), points(.001)) == (
        "50%", "2.5 min", "+5", "−12", "0")
    set_lang("fr")
    assert (pct(.5), secs(150)) == ("50 %", "2,5 min")


def test_advice_has_no_language_mixed_in():
    titles = [i.title for i in generate(Analysis(simulate_store()))]
    assert titles and not set("".join(titles)) & set(FRENCH)
