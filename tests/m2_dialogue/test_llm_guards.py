# module 2: the dialogue manager doesn't just trust the LLM

from tests.fakes import FakeLLM
from visa_assistant.config import Config
from visa_assistant.factory import build_assistant


def test_llm_hallucinated_slot_is_still_validated_by_code():
    llm = FakeLLM([{"intent": "provide_info", "destination": "Atlantis"}])
    dm = build_assistant(Config(llm_provider="heuristic", state_backend="memory", use_llm_responses=False), llm=llm)
    reply = dm.handle("s", "take me somewhere nice").reply
    assert "don't recognise 'Atlantis'" in reply


def test_llm_cannot_reset_session_without_explicit_request():
    llm = FakeLLM([{"intent": "provide_info", "nationality": "India", "destination": "Japan", "purpose": "tourist"},
                   {"intent": "restart"}])
    dm = build_assistant(Config(llm_provider="heuristic", state_backend="memory", use_llm_responses=False), llm=llm)
    dm.handle("s", "Indian tourist going to Japan")
    dm.handle("s", "try again")  # LLM wrongly says "restart" here
    assert dm.store.load("s").destination == "Japan"
