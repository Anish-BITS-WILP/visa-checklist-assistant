import pytest

from visa_assistant.config import Config
from visa_assistant.factory import build_assistant
from visa_assistant.m3_rules.failure_injection import FailureInjector


@pytest.fixture
def make_dm():
    # always the same: offline NLU, template replies, state in memory
    def _make(injector=None):
        cfg = Config(llm_provider="heuristic", state_backend="memory", use_llm_responses=False)
        return build_assistant(cfg, injector=injector or FailureInjector(), use_llm_factory=False)
    return _make


@pytest.fixture
def dm(make_dm):
    return make_dm()
