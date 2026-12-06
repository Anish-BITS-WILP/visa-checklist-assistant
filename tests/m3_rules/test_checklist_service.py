import json

import pytest

from visa_assistant.m3_rules.checklist_service import ChecklistService
from visa_assistant.m3_rules.failure_injection import FailureInjector
from visa_assistant.m3_rules.rules_lookup import RulesService
from visa_assistant.models import ServiceError, SessionState


@pytest.fixture(scope="module")
def rule():
    return RulesService().lookup("India", "Germany", "tourist")


@pytest.fixture
def diff(rule):
    return RulesService.diff(rule, ["passport", "photos"])


def test_save_in_memory_returns_verifiable_id(rule, diff):
    svc = ChecklistService(None)
    saved = svc.save(rule, diff)
    assert saved.checklist_id.startswith("VC-") and len(saved.checklist_id) == 11
    assert (saved.nationality, saved.destination, saved.purpose, saved.rule_id) == \
           ("India", "Germany", "tourist", "R-IN-DE-TOU")
    assert svc.verify(saved.checklist_id) and svc.get(saved.checklist_id) == saved
    assert not svc.verify("VC-NOTREAL")


def test_save_to_file_persists_across_instances(tmp_path, rule, diff):
    path = tmp_path / "data" / "saved_checklists.json"
    saved = ChecklistService(path).save(rule, diff)
    again = ChecklistService(path)
    assert again.get(saved.checklist_id).diff.required_missing == diff.required_missing
    assert json.loads(path.read_text())["checklists"][saved.checklist_id]["rule_id"] == "R-IN-DE-TOU"
    assert not list(path.parent.glob("*.tmp"))  # temp file cleaned up


def test_ids_are_unique(rule, diff):
    svc = ChecklistService(None)
    ids = {svc.save(rule, diff).checklist_id for _ in range(20)}
    assert len(ids) == 20 and len(svc.list()) == 20


def test_id_collision_is_retried(rule, diff):
    ids = iter(["VC-AAAAAAAA", "VC-AAAAAAAA", "VC-BBBBBBBB"])
    svc = ChecklistService(None, id_factory=lambda: next(ids))
    assert svc.save(rule, diff).checklist_id == "VC-AAAAAAAA"
    assert svc.save(rule, diff).checklist_id == "VC-BBBBBBBB"


def test_lookup_is_case_insensitive(rule, diff):
    svc = ChecklistService(None)
    cid = svc.save(rule, diff).checklist_id
    assert svc.get(cid.lower()) is not None


def test_failed_save_writes_nothing(tmp_path, rule, diff):
    path = tmp_path / "saved.json"
    svc = ChecklistService(path, FailureInjector.from_config(fail_save="error:1"))
    with pytest.raises(ServiceError) as e:
        svc.save(rule, diff)
    assert e.value.transient and not path.exists()
    assert svc.save(rule, diff).checklist_id  # retry works
    assert len(svc.list()) == 1


def test_saved_diff_is_a_snapshot(rule, diff):
    svc = ChecklistService(None)
    saved = svc.save(rule, diff)
    expected = list(diff.required_missing)
    diff.required_missing.clear()  # caller changes its diff after saving
    assert svc.get(saved.checklist_id).diff.required_missing == expected != []


def test_corrupted_store_is_not_overwritten(tmp_path, rule, diff):
    path = tmp_path / "saved.json"
    path.write_text("{not json")
    with pytest.raises(ServiceError) as e:
        ChecklistService(path).save(rule, diff)
    assert e.value.transient is False and path.read_text() == "{not json"


def test_save_from_state(rule, diff):
    svc = ChecklistService(None)
    state = SessionState(session_id="s1", nationality="India", destination="Germany", purpose="tourist", rule=rule)
    assert svc.save_from_state(state, diff).rule_id == "R-IN-DE-TOU"
    with pytest.raises(ValueError):
        svc.save_from_state(SessionState(session_id="s2"), diff)


def test_fixed_clock_for_reproducible_records(rule, diff):
    svc = ChecklistService(None, clock=lambda: "2026-01-01T00:00:00+00:00")
    assert svc.save(rule, diff).saved_at == "2026-01-01T00:00:00+00:00"
