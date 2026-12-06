# The data files must only use values Module 1 can produce, or lookups would silently miss.

import pytest

from visa_assistant.m1_nlu.normalizer import vocab
from visa_assistant.m3_rules.data import build_rules
from visa_assistant.m3_rules.retriever import Retriever
from visa_assistant.m3_rules.rules_lookup import RULES_FILE, load_rules


@pytest.fixture(scope="module")
def rules():
    return load_rules(RULES_FILE)


def test_every_rule_uses_known_countries_purposes_and_documents(rules):
    v = vocab()
    for r in rules:
        assert r.nationality in v["countries"], r.rule_id
        assert r.destination in v["countries"], r.rule_id
        assert r.purpose in v["purposes"], r.rule_id
        unknown = set(r.required_docs + r.optional_docs) - set(v["documents"])
        assert not unknown, f"{r.rule_id}: {unknown}"


def test_every_rule_requires_a_passport_and_has_a_source(rules):
    assert all("passport" in r.required_docs and r.source for r in rules)


def test_full_coverage_for_listed_countries(rules):
    expected = sum(1 for n in build_rules.NATIONALITIES for d in build_rules.DESTINATIONS if n != d) * 6
    assert len(rules) == expected


def test_json_matches_the_build_script(rules):
    # if this fails, someone edited one without the other: rerun build_rules.py
    assert [r.model_dump() for r in rules] == build_rules.build()


def test_faq_scopes_use_known_values():
    v = vocab()
    for e in Retriever().entries:
        assert set(e.destinations) <= set(v["countries"]), e.id
        assert set(e.purposes) <= set(v["purposes"]), e.id
        assert e.source and e.answer, e.id
