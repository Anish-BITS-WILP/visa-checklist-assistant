# Adapter between the M3 services (rules_lookup, checklist_service, retriever) and the calls the
# Dialogue Manager makes. The services themselves are not changed; these wrappers only translate:
#   rules.lookup()      -> a Rule, or a NotFound saying what we do have
#   rules.supported()   -> the countries and purposes we know
#   checklists.save()   -> takes the session state
#   retriever.answer()  -> takes the session state, returns text + source

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Union

from visa_assistant.m3_rules.checklist_service import ChecklistService
from visa_assistant.m3_rules.failure_injection import FailureInjector
from visa_assistant.m3_rules.retriever import Retriever
from visa_assistant.m3_rules.rules_lookup import NotFound, RulesService, diff_documents
from visa_assistant.models import Rule, SavedChecklist, ServiceError, SessionState

RULES_FILE = Path(__file__).resolve().parents[1] / "m3_rules" / "data" / "rules.json"


class RulesAdapter:
    def __init__(self, service: Optional[RulesService] = None, injector: Optional[FailureInjector] = None):
        self.service = service or RulesService(rules_file=RULES_FILE, injector=injector)

    # the rule, or NotFound; ServiceError (injected failure) passes through
    def lookup(self, nationality: str, destination: str, purpose: str) -> Union[Rule, NotFound]:
        rule = self.service.lookup(nationality, destination, purpose)
        if rule is not None:
            return rule
        rules = self.service.rules
        return NotFound(
            nationality, destination, purpose,
            other_purposes=sorted(self.service.purposes_for(nationality, destination)),
            other_destinations=sorted({r.destination for r in rules if r.nationality == nationality}),
            supported_nationalities=self.service.nationalities(),
        )

    # used in the "I don't recognise..." messages
    def supported(self) -> dict[str, list[str]]:
        return {
            "nationalities": self.service.nationalities(),
            "destinations": self.service.destinations(),
            "purposes": sorted({r.purpose for r in self.service.rules}),
        }


class ChecklistAdapter:
    def __init__(self, service: ChecklistService):
        self.service = service

    def save(self, state: SessionState) -> SavedChecklist:
        if state.rule is None:
            raise ServiceError("nothing to save: no checklist yet", transient=False)
        return self.service.save(state.rule, diff_documents(state.rule, state.docs_held))

    def get(self, checklist_id: str) -> Optional[SavedChecklist]:
        return self.service.get(checklist_id)


@dataclass
class Answer:
    text: str
    source: str
    score: float


class RetrieverAdapter:
    def __init__(self, service: Optional[Retriever] = None):
        self.service = service or Retriever()

    # best FAQ answer for the question (using the trip's destination and purpose as context), or None
    def answer(self, question: str, state: Optional[SessionState] = None) -> Optional[Answer]:
        hit = self.service.answer(question, getattr(state, "destination", None), getattr(state, "purpose", None))
        if hit is None:
            return None
        return Answer(text=hit.answer, source=f"{hit.faq_id}, {hit.source}", score=hit.score)
