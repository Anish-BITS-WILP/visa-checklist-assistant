# module 4: replies, and the check that stops the LLM from adding facts

from tests.fakes import FakeLLM
from visa_assistant.config import Config
from visa_assistant.factory import build_assistant
from visa_assistant.m4_response.responder import grounded


# assistant that uses templates only, then we plug an LLM into the responder
def assistant_with_llm(llm, **cfg):
    dm = build_assistant(Config(llm_provider="heuristic", state_backend="memory", **cfg), llm=None, use_llm_factory=False)
    dm.responder.llm, dm.responder.use_llm = llm, True
    return dm


def test_grounding_accepts_faithful_rewrite_and_rejects_invention():
    original = "Which country do you want to travel to?"
    assert grounded(original, "Where would you like to travel to?")
    assert not grounded(original, "Which country - maybe Germany - do you want to travel to?")
    assert not grounded("Updated purpose: tourist -> business. [RULE-IN-DE-BUSINESS]",
                        "Done, purpose changed. [RULE-IN-DE-TOURIST]")
    assert not grounded("It takes 15 working days.", "It takes 3 working days.")


def test_llm_rephrase_rejected_when_it_invents_facts():
    llm = FakeLLM([], text_out="Sure! You also need a Business invitation letter and Germany is great.")
    reply = assistant_with_llm(llm, use_llm_responses=True).handle("s", "I am from India").reply
    assert "Business invitation letter" not in reply and "Which country do you want to travel to?" in reply


def test_llm_rephrase_accepted_when_grounded():
    llm = FakeLLM([], text_out="Thanks - nationality: India noted.\n\nGreat! Which country would you like to travel to?")
    assert "Great! Which country would you like to travel to?" in assistant_with_llm(llm).handle("s", "I'm from India").reply


def test_greeting_is_never_rephrased():
    llm = FakeLLM([], text_out="REWRITTEN")
    assert "REWRITTEN" not in assistant_with_llm(llm).handle("s", "hello").reply


def test_checklist_text_is_never_rephrased():
    llm = FakeLLM([], text_out="REWRITTEN")
    reply = assistant_with_llm(llm).handle("s", "Indian tourist going to Japan").reply
    assert "REWRITTEN" not in reply and "RULE-IN-JP-TOURIST" in reply
