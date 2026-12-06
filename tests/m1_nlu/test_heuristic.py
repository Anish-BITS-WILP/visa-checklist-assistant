import pytest

from visa_assistant.models import SessionState
from visa_assistant.m1_nlu.heuristic import heuristic_extract as ex


def test_multi_slot_message():
    r = ex("I'm an Indian citizen and I want to visit Germany for tourism")
    assert (r.nationality, r.destination, r.purpose) == ("Indian", "Germany", "tourist")


def test_from_to_roles():
    r = ex("Travelling from India to Japan")
    assert (r.nationality, r.destination) == ("India", "Japan")


def test_demonym_before_visa_is_destination():
    assert ex("I need a German visa").destination == "German"


def test_bare_reply_uses_awaiting_slot():
    st = SessionState(session_id="x", awaiting_slot="nationality")
    assert ex("India", st).nationality == "India"


def test_unknown_capitalised_country_is_passed_through():
    assert ex("I'm from Narnia").nationality == "Narnia"


def test_weekday_is_not_treated_as_country():
    r = ex("make it Friday instead, going to Japan")
    assert r.destination == "Japan" and r.nationality is None


def test_negated_documents():
    r = ex("I have a passport but I don't have photos")
    assert r.docs_held == ["passport"] and r.docs_removed == ["photos"]


def test_have_and_no_in_one_clause():
    r = ex("I have a passport and no insurance")
    assert r.docs_held == ["passport"] and r.docs_removed == ["insurance"]


def test_admission_letter_is_not_student_purpose():
    r = ex("I have my admission letter")
    assert r.purpose is None and r.docs_held == ["admission_letter"]


def test_question_about_document_is_not_possession():
    r = ex("Do I need travel insurance?")
    assert r.intent == "ask_question" and r.docs_held == []


@pytest.mark.parametrize("msg,intent", [("yes", "confirm"), ("go ahead", "confirm"), ("no", "deny"), ("hello", "greet"),
                                        ("will I get approved?", "out_of_scope"), ("start over", "restart"),
                                        ("how long does it take?", "ask_question")])
def test_intents(msg, intent):
    assert ex(msg).intent == intent
