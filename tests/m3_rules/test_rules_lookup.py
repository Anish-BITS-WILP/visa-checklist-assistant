import json

import pytest

from visa_assistant.m3_rules.failure_injection import FailureInjector
from visa_assistant.m3_rules.rules_lookup import RulesService, diff_documents, load_rules
from visa_assistant.models import ServiceError


@pytest.fixture(scope="module")
def rules():
    return RulesService()


def test_lookup_finds_the_demo_route(rules):
    r = rules.lookup("India", "Germany", "tourist")
    assert r.rule_id == "R-IN-DE-TOU"
    assert {"passport", "insurance", "bank_statements"} <= set(r.required_docs)
    assert r.source and r.processing_days > 0 and "Synthetic" in r.notes


def test_lookup_is_case_insensitive(rules):
    assert rules.lookup("india", " GERMANY ", "Tourist").rule_id == "R-IN-DE-TOU"


def test_correction_changes_the_rule(rules):
    tourist = rules.lookup("India", "Germany", "tourist")
    business = rules.lookup("India", "Germany", "business")
    assert business.rule_id != tourist.rule_id and "invitation_letter" in business.required_docs


@pytest.mark.parametrize("nat,dest,purpose", [("India", "North Korea", "tourist"),   # destination not covered
                                              ("Russia", "Germany", "tourist"),      # nationality not covered
                                              ("India", "India", "tourist"),         # own country
                                              ("India", "Germany", "")])             # slot missing
def test_no_rule_returns_none(rules, nat, dest, purpose):
    assert rules.lookup(nat, dest, purpose) is None


def test_visa_free_route_needs_only_passport_and_eta(rules):
    r = rules.lookup("United Kingdom", "United States", "tourist")
    assert r.required_docs == ["passport", "application_form"] and "ESTA" in r.notes
    assert rules.lookup("United States", "Germany", "tourist").required_docs == ["passport"]


def test_lookup_returns_a_copy(rules):
    r = rules.lookup("India", "Germany", "tourist")
    r.required_docs.append("banana")
    assert "banana" not in rules.lookup("India", "Germany", "tourist").required_docs


def test_injected_failure_raises_then_recovers():
    svc = RulesService(injector=FailureInjector.from_config(fail_lookup="error:1"))
    with pytest.raises(ServiceError):
        svc.lookup("India", "Germany", "tourist")
    assert svc.lookup("India", "Germany", "tourist") is not None


def test_diff_keeps_rule_order_and_ignores_unrelated_docs(rules):
    r = rules.lookup("India", "Germany", "tourist")
    d = diff_documents(r, ["insurance", "passport", "employer_letter", "admission_letter"])
    assert d.required_have == ["passport", "insurance"]
    assert d.required_missing == [x for x in r.required_docs if x not in ("passport", "insurance")]
    assert d.optional_have == ["employer_letter"]
    assert "admission_letter" not in d.model_dump_json()


def test_diff_with_everything_has_nothing_missing(rules):
    r = rules.lookup("India", "United Kingdom", "student")
    d = rules.diff(r, r.required_docs + r.optional_docs)
    assert d.required_missing == [] and d.optional_missing == []


def test_purposes_for_suggests_alternatives(rules):
    assert rules.purposes_for("India", "Japan") == ["tourist", "business", "student", "work", "medical", "transit"]
    assert rules.purposes_for("India", "North Korea") == []


def test_get_by_id(rules):
    assert rules.get("R-IN-DE-TOU").destination == "Germany"
    assert rules.get("nope") is None


def _write_rules(tmp_path, rules):
    p = tmp_path / "rules.json"
    p.write_text(json.dumps({"rules": rules}))
    return p


BASE = dict(rule_id="R1", nationality="A", destination="B", purpose="tourist", required_docs=["passport"])


@pytest.mark.parametrize("bad", [[BASE, BASE | {"purpose": "work"}],              # duplicate id
                                 [BASE, BASE | {"rule_id": "R2"}],                # duplicate route
                                 [BASE | {"required_docs": []}],                  # nothing required
                                 [BASE | {"optional_docs": ["passport"]}]])       # required and optional
def test_bad_rule_files_are_rejected(tmp_path, bad):
    with pytest.raises(ValueError):
        load_rules(_write_rules(tmp_path, bad))


def test_custom_rules_file(tmp_path):
    svc = RulesService(rules_file=_write_rules(tmp_path, [BASE]))
    assert svc.lookup("a", "b", "tourist").rule_id == "R1"
