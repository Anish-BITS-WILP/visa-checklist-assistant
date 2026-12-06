import pytest

from visa_assistant.m3_rules.failure_injection import FailureInjector, parse_spec
from visa_assistant.models import ServiceError


def test_no_spec_never_fails():
    inj = FailureInjector.from_config("", "")
    for _ in range(5):
        inj.check("lookup")
        inj.check("save")
    assert not inj.is_armed("lookup") and not inj.is_armed("save")


def test_error_2_fails_twice_then_recovers():
    inj = FailureInjector.from_config(fail_lookup="error:2")
    for _ in range(2):
        with pytest.raises(ServiceError) as e:
            inj.check("lookup")
        assert e.value.transient
    inj.check("lookup")  # third call works
    assert [o for _, o in inj.log] == ["fail:error", "fail:error", "ok"]


def test_fatal_is_not_transient():
    inj = FailureInjector.from_config(fail_save="fatal")
    with pytest.raises(ServiceError) as e:
        inj.check("save")
    assert e.value.transient is False


def test_services_are_independent():
    inj = FailureInjector.from_config(fail_lookup="error")
    inj.check("save")
    with pytest.raises(ServiceError):
        inj.check("lookup")


def test_forever_until_disarmed():
    inj = FailureInjector()
    inj.arm("save", "timeout:*")
    for _ in range(4):
        with pytest.raises(ServiceError, match="timed out"):
            inj.check("save")
    assert inj.remaining("save") is None
    inj.disarm("save")
    inj.check("save")


@pytest.mark.parametrize("spec", ["boom", "error:x", "error:-1"])
def test_bad_specs_are_rejected(spec):
    with pytest.raises(ValueError):
        parse_spec(spec)


def test_zero_count_means_off():
    assert parse_spec("error:0") is None


def test_unknown_service_is_rejected():
    with pytest.raises(ValueError):
        FailureInjector().arm("payments", "error")
