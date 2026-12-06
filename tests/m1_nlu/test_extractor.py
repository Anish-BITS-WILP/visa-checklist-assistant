# module 1: the LLM extractor (tested with a fake LLM)

from tests.fakes import FakeLLM
from visa_assistant.m1_nlu.extractor import Extractor
from visa_assistant.models import SessionState


def test_llm_extraction_is_used_and_validated():
    llm = FakeLLM([{"intent": "provide_info", "nationality": "India", "destination": "Germany", "purpose": "tourist"}])
    ex = Extractor(llm)
    r = ex.extract("anything", SessionState(session_id="s"))
    assert r.destination == "Germany" and ex.last_source == "llm:fake"


def test_invalid_llm_output_is_retried_once_with_error_feedback():
    llm = FakeLLM([{"intent": "not-a-real-intent"}, {"intent": "greet"}])
    ex = Extractor(llm)
    assert ex.extract("hi", SessionState(session_id="s")).intent == "greet"
    assert llm.calls == 2 and "invalid" in llm.prompts[1]


def test_llm_failure_falls_back_to_heuristic():
    llm = FakeLLM([RuntimeError("boom")])
    ex = Extractor(llm)
    r = ex.extract("I'm Indian going to Japan for tourism", SessionState(session_id="s"))
    assert r.destination == "Japan" and ex.last_source == "heuristic-fallback" and "boom" in ex.last_error
