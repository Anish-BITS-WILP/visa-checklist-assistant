# Mock visa-rules service: finds the rule for (nationality, destination, purpose) and compares
# the user's documents with it. Rules only come from data/visa_rules.json, never made up.

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

from visa_assistant.m3_rules.failure_injection import FailureInjector
from visa_assistant.models import DocDiff, Rule

RULES_FILE = Path(__file__).resolve().parent / "data" / "visa_rules.json"


# No rule matched: says what we do have, so the user can change something (used by the M3 adapter)
@dataclass
class NotFound:
    nationality: str
    destination: str
    purpose: str
    other_purposes: list[str] = field(default_factory=list)
    other_destinations: list[str] = field(default_factory=list)
    supported_nationalities: list[str] = field(default_factory=list)


def _key(nationality: str, destination: str, purpose: str) -> tuple[str, str, str]:
    return nationality.strip().lower(), destination.strip().lower(), purpose.strip().lower()


def load_rules(path: Path = RULES_FILE) -> list[Rule]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    rules = [Rule.model_validate(r) for r in raw["rules"]]
    seen_ids, seen_keys = set(), set()
    for r in rules:
        key = _key(r.nationality, r.destination, r.purpose)
        if r.rule_id in seen_ids:
            raise ValueError(f"duplicate rule_id {r.rule_id}")
        if key in seen_keys:
            raise ValueError(f"two rules for {key}")
        if not r.required_docs:
            raise ValueError(f"rule {r.rule_id} has no required documents")
        if set(r.required_docs) & set(r.optional_docs):
            raise ValueError(f"rule {r.rule_id} lists a document as both required and optional")
        seen_ids.add(r.rule_id)
        seen_keys.add(key)
    return rules


# Which of the rule's documents the user has and which are missing. Keeps the rule's order.
def diff_documents(rule: Rule, docs_held: Iterable[str]) -> DocDiff:
    held = set(docs_held)
    return DocDiff(
        required_have=[d for d in rule.required_docs if d in held],
        required_missing=[d for d in rule.required_docs if d not in held],
        optional_have=[d for d in rule.optional_docs if d in held],
        optional_missing=[d for d in rule.optional_docs if d not in held],
    )


class RulesService:
    def __init__(self, rules_file: Optional[Path] = None, injector: Optional[FailureInjector] = None):
        self.rules_file = Path(rules_file) if rules_file else RULES_FILE
        self.injector = injector or FailureInjector()
        self.rules = load_rules(self.rules_file)
        self._by_key = {_key(r.nationality, r.destination, r.purpose): r for r in self.rules}
        self._by_id = {r.rule_id: r for r in self.rules}

    # The rule, or None if the dataset has no rule for this trip (-> NO_RULE).
    # Raises ServiceError when a failure is injected (-> SERVICE_ERROR).
    def lookup(self, nationality: str, destination: str, purpose: str) -> Optional[Rule]:
        self.injector.check("lookup")
        if not (nationality and destination and purpose):
            return None
        rule = self._by_key.get(_key(nationality, destination, purpose))
        return rule.model_copy(deep=True) if rule else None  # a copy, so callers can't change our data

    def get(self, rule_id: str) -> Optional[Rule]:
        rule = self._by_id.get(rule_id)
        return rule.model_copy(deep=True) if rule else None

    @staticmethod
    def diff(rule: Rule, docs_held: Iterable[str]) -> DocDiff:
        return diff_documents(rule, docs_held)

    # Purposes we DO have for this pair, to suggest alternatives when there's no rule.
    def purposes_for(self, nationality: str, destination: str) -> list[str]:
        nat, dest = nationality.strip().lower(), destination.strip().lower()
        return [r.purpose for r in self.rules if r.nationality.lower() == nat and r.destination.lower() == dest]

    def nationalities(self) -> list[str]:
        return sorted({r.nationality for r in self.rules})

    def destinations(self) -> list[str]:
        return sorted({r.destination for r in self.rules})

    def has_nationality(self, nationality: str) -> bool:
        return nationality.strip().lower() in {n.lower() for n in self.nationalities()}

    def has_destination(self, destination: str) -> bool:
        return destination.strip().lower() in {d.lower() for d in self.destinations()}
