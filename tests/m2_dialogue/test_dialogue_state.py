
from visa_assistant.config import Config
from visa_assistant.m2_dialogue.state_store import JsonFileStore


def test_state_survives_restart(tmp_path, make_dm):
    from visa_assistant.factory import build_assistant
    cfg = Config(llm_provider="heuristic", state_backend="file", data_dir=tmp_path, use_llm_responses=False)
    dm1 = build_assistant(cfg, use_llm_factory=False)
    dm1.handle("persist", "Indian tourist going to Japan")
    dm2 = build_assistant(cfg, use_llm_factory=False)  # "restart"
    assert "RULE-IN-JP-TOURIST" in dm2.handle("persist", "I have a passport").reply
    assert dm2.store.load("persist").docs_held == ["passport"]


def test_corrupt_state_file_starts_fresh(tmp_path):
    store = JsonFileStore(tmp_path)
    (tmp_path / "sessions" / "bad.json").write_text("{not json")
    assert store.load("bad") is None


def test_correction_resets_confirmation_and_saved_id(dm):
    dm.handle("s", "Indian tourist going to Japan")
    dm.handle("s", "yes")
    st = dm.store.load("s")
    assert st.saved_checklist_id and st.step == "done"
    dm.handle("s", "actually I'm going to Canada")
    st = dm.store.load("s")
    assert st.saved_checklist_id is None and st.last_saved_id and st.pending_confirmation and st.destination == "Canada"


def test_sessions_are_isolated(dm):
    dm.handle("a", "Indian tourist going to Japan")
    assert dm.store.load("b") is None


def test_restart_clears_state(dm):
    dm.handle("s", "Indian tourist going to Japan")
    reply = dm.handle("s", "start over").reply
    assert "starting fresh" in reply and dm.store.load("s").destination is None


def test_unrelated_message_midflow_reasks_current_question(dm):
    dm.handle("s", "I'm from India")
    reply = dm.handle("s", "blah blah").reply
    assert "didn't catch" in reply and "Which country do you want to travel to?" in reply


def test_ambiguity_reasked_if_user_does_not_answer(dm):
    dm.handle("s", "Indian going to Korea for tourism")
    reply = dm.handle("s", "hmm").reply
    assert "South Korea or North Korea" in reply


def test_very_long_input_is_truncated_not_crashing(dm):
    assert dm.handle("s", "Indian tourist going to Japan " + "x" * 50000).reply
