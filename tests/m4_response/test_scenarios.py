import pytest

from tests.scenarios import SCENARIOS
from visa_assistant.m3_rules.failure_injection import FailureInjector


def run_scenario(make_dm, sc):
    inj = FailureInjector()
    dm = make_dm(inj)
    arm = sc.get("arm")
    results = []
    for i, (msg, must, must_not) in enumerate(sc["turns"]):
        if arm and arm[0] == i:
            inj.arm(arm[1], arm[2], arm[3])
        results.append((msg, dm.handle(f"s-{sc['id']}", msg).reply, must, must_not))
    return results


@pytest.mark.parametrize("sc", SCENARIOS, ids=[s["id"] for s in SCENARIOS])
def test_scenario(make_dm, sc):
    for msg, reply, must, must_not in run_scenario(make_dm, sc):
        for needle in must:
            assert needle in reply, f"[{sc['id']}] after {msg!r} expected {needle!r} in:\n{reply}"
        for needle in must_not:
            assert needle not in reply, f"[{sc['id']}] after {msg!r} did not expect {needle!r} in:\n{reply}"
