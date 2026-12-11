from visa_assistant.integration.adapter import ChecklistAdapter, RetrieverAdapter, RulesAdapter
from visa_assistant.m3_rules.checklist_service import ChecklistService
from visa_assistant.m3_rules.failure_injection import FailureInjector
from visa_assistant.m3_rules.rules_lookup import NotFound
from visa_assistant.models import Rule, ServiceError, SessionState


def test_lookup_returns_rule():
    rule = RulesAdapter().lookup("India", "Germany", "tourist")
    assert isinstance(rule, Rule) and rule.rule_id == "RULE-IN-DE-TOURIST"


def test_lookup_no_rule_returns_notfound_with_alternatives():
    result = RulesAdapter().lookup("Brazil", "United Arab Emirates", "student")
    assert isinstance(result, NotFound)
    assert result.supported_nationalities and result.other_destinations


def test_lookup_failure_is_a_service_error():
    inj = FailureInjector()
    inj.arm("lookup", "error", 1)
    try:
        RulesAdapter(injector=inj).lookup("India", "Japan", "tourist")
        assert False, "expected ServiceError"
    except ServiceError as e:
        assert e.transient


def test_supported_lists():
    s = RulesAdapter().supported()
    assert set(s) == {"nationalities", "destinations", "purposes"} and "India" in s["nationalities"]


def test_save_takes_the_state():
    rules = RulesAdapter()
    state = SessionState(session_id="x", nationality="India", destination="Japan", purpose="tourist",
                         docs_held=["passport"])
    state.rule = rules.lookup("India", "Japan", "tourist")
    saved = ChecklistAdapter(ChecklistService()).save(state)
    assert saved.rule_id == state.rule.rule_id and "passport" in saved.diff.required_have


def test_save_without_rule_fails_cleanly():
    try:
        ChecklistAdapter(ChecklistService()).save(SessionState(session_id="x"))
        assert False, "expected ServiceError"
    except ServiceError as e:
        assert not e.transient


def test_retriever_answer_has_text_and_source():
    ans = RetrieverAdapter().answer("What are the requirements for passport photographs?")
    assert ans and "35 x 45 mm" in ans.text and ans.source.startswith("FAQ-")


def test_retriever_no_match_is_none():
    assert RetrieverAdapter().answer("zzz qqq xyzzy") is None
