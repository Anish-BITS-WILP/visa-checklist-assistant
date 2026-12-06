import pytest

from visa_assistant.models import ExtractionResult
from visa_assistant.m1_nlu.normalizer import match_option, resolve_country, resolve_doc, resolve_purpose, validate


@pytest.mark.parametrize("raw,expected", [("USA", "United States"), ("uk", "United Kingdom"), ("Indian", "India"),
                                          ("  the UAE ", "United Arab Emirates"), ("Germny", "Germany")])
def test_country_aliases_demonyms_and_typos(raw, expected):
    r = resolve_country(raw)
    assert (r.status, r.value) == ("ok", expected)


def test_ambiguous_country_returns_options():
    r = resolve_country("Korea")
    assert r.status == "ambiguous" and r.options == ["South Korea", "North Korea"]


def test_unknown_country_is_invalid():
    assert resolve_country("Narnia").status == "invalid"


def test_short_garbage_is_not_fuzzy_matched():
    assert resolve_country("xz").status == "invalid"  # too short to fuzzy match safely


@pytest.mark.parametrize("raw,expected", [("holiday", "tourist"), ("conference", "business"), ("studying", "student")])
def test_purpose_aliases(raw, expected):
    assert resolve_purpose(raw).value == expected


def test_doc_aliases():
    assert resolve_doc("IELTS") == "language_cert"
    assert resolve_doc("hotel booking") == "accommodation"
    assert resolve_doc("banana") is None


def test_validate_reports_issues_and_drops_removed_docs():
    rep = validate(ExtractionResult(nationality="Narnia", destination="Korea", purpose="holiday",
                                    docs_held=["passport", "photos"], docs_removed=["photos", "xyz"]))
    assert {i.slot: i.kind for i in rep.issues} == {"nationality": "invalid", "destination": "ambiguous"}
    assert rep.purpose == "tourist"
    assert rep.docs_held == ["passport"] and rep.docs_removed == ["photos"] and rep.unknown_docs == ["xyz"]


@pytest.mark.parametrize("text,expected", [("the south one", "South Korea"), ("North", "North Korea"),
                                           ("second", "North Korea"), ("South Korea", "South Korea"), ("whatever", None)])
def test_match_option(text, expected):
    assert match_option(text, ["South Korea", "North Korea"]) == expected


@pytest.mark.parametrize("raw,kind,expected", [("business trip", "purpose", "business"), ("going to Germany", "country", "Germany"),
                                               ("my passport copy", "doc", "passport")])
def test_phrases_from_llm_are_resolved(raw, kind, expected):
    from visa_assistant.m1_nlu.normalizer import resolve_country, resolve_doc, resolve_purpose
    got = {"purpose": lambda: resolve_purpose(raw).value, "country": lambda: resolve_country(raw).value,
           "doc": lambda: resolve_doc(raw)}[kind]()
    assert got == expected
