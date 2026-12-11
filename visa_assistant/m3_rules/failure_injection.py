# Fake outages for the mock services, so we can demo and test failure handling.
#
# Spec format (FAIL_LOOKUP / FAIL_SAVE in .env, or arm() in code):
#   ""          no failures
#   "error"     fail once with a transient error (retrying can work)
#   "error:2"   fail the next 2 calls, then work again
#   "timeout:1" like error, but the message says it timed out
#   "fatal"     fail once with a permanent error (retrying won't help)
#   "error:*"   fail every call until disarmed

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from visa_assistant.models import ServiceError

SERVICES = ("lookup", "save", "faq")
_KINDS = {
    "error": ("{service} service is temporarily unavailable", True),
    "timeout": ("{service} service timed out", True),
    "fatal": ("{service} service failed permanently", False),
}


@dataclass
class _Plan:
    kind: str
    remaining: Optional[int]  # None = forever


def parse_spec(spec: str) -> Optional[_Plan]:
    spec = (spec or "").strip().lower()
    if not spec or spec in ("none", "off", "0"):
        return None
    kind, _, count = spec.partition(":")
    if kind not in _KINDS:
        raise ValueError(f"unknown failure kind {kind!r} in {spec!r}; use error, timeout or fatal")
    if count in ("", None):
        return _Plan(kind, 1)
    if count in ("*", "always", "inf"):
        return _Plan(kind, None)
    if not count.isdigit():
        raise ValueError(f"bad failure count in {spec!r}")
    return _Plan(kind, int(count)) if int(count) > 0 else None


@dataclass
class FailureInjector:
    plans: dict[str, _Plan] = field(default_factory=dict)
    log: list[tuple[str, str]] = field(default_factory=list)  # (service, "ok" or "fail:<kind>")

    @classmethod
    def from_config(cls, fail_lookup: str = "", fail_save: str = "") -> "FailureInjector":
        inj = cls()
        inj.arm("lookup", fail_lookup)
        inj.arm("save", fail_save)
        return inj

    def arm(self, service: str, spec: str, times: Optional[int] = None) -> None:
        if times is not None:  # also accept arm("save", "error", 2), same as arm("save", "error:2")
            spec = f"{spec}:{times}"
        if service not in SERVICES:
            raise ValueError(f"unknown service {service!r}; use one of {SERVICES}")
        plan = parse_spec(spec)
        if plan is None:
            self.plans.pop(service, None)
        else:
            self.plans[service] = plan

    def disarm(self, service: Optional[str] = None) -> None:
        if service is None:
            self.plans.clear()
        else:
            self.plans.pop(service, None)

    def remaining(self, service: str) -> Optional[int]:
        plan = self.plans.get(service)
        if plan is None:
            return 0
        return plan.remaining  # None = forever

    def is_armed(self, service: str) -> bool:
        return service in self.plans

    # Called at the START of every mock service call, before it does anything.
    def check(self, service: str) -> None:
        plan = self.plans.get(service)
        if plan is None:
            self.log.append((service, "ok"))
            return
        if plan.remaining is not None:
            plan.remaining -= 1
            if plan.remaining <= 0:
                del self.plans[service]
        self.log.append((service, f"fail:{plan.kind}"))
        message, transient = _KINDS[plan.kind]
        raise ServiceError(message.format(service=service), transient=transient)
