# Data classes shared by all four modules.

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

SLOTS = ("nationality", "destination", "purpose")

Intent = Literal["provide_info", "correct", "confirm", "deny", "ask_question", "greet", "out_of_scope", "restart"]

ActionKind = Literal[
    "GREET", "ASK_SLOT", "CLARIFY", "INVALID_VALUE", "PRESENT_CHECKLIST", "NO_RULE", "SAVED", "SAVE_FAILED",
    "CONFIRM_DECLINED", "NOTHING_TO_CONFIRM", "ANSWER_QUESTION", "NO_ANSWER", "REFUSE", "SERVICE_ERROR",
    "RESTARTED", "FALLBACK", "SUMMARY",
]


class ExtractionResult(BaseModel):
    intent: Intent = "provide_info"
    nationality: Optional[str] = None
    destination: Optional[str] = None
    purpose: Optional[str] = None
    docs_held: list[str] = Field(default_factory=list)
    docs_removed: list[str] = Field(default_factory=list)
    question: Optional[str] = None


class SlotIssue(BaseModel):
    slot: str
    kind: Literal["invalid", "ambiguous"]
    raw: str
    options: list[str] = Field(default_factory=list)


class ValidationReport(BaseModel):
    nationality: Optional[str] = None
    destination: Optional[str] = None
    purpose: Optional[str] = None
    docs_held: list[str] = Field(default_factory=list)
    docs_removed: list[str] = Field(default_factory=list)
    unknown_docs: list[str] = Field(default_factory=list)
    issues: list[SlotIssue] = Field(default_factory=list)


class Rule(BaseModel):
    rule_id: str
    nationality: str
    destination: str
    purpose: str
    required_docs: list[str]
    optional_docs: list[str] = Field(default_factory=list)
    notes: str = ""
    processing_days: int = 0
    source: str = ""


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class SessionState(BaseModel):
    session_id: str
    nationality: Optional[str] = None
    destination: Optional[str] = None
    purpose: Optional[str] = None
    docs_held: list[str] = Field(default_factory=list)
    rule: Optional[Rule] = None
    step: Literal["collect", "confirm", "review", "done"] = "collect"
    awaiting_slot: Optional[str] = None  # the slot we just asked about
    pending_clarification: Optional[dict[str, Any]] = None  # {"slot", "options"}
    pending_confirmation: bool = False  # waiting for the user's yes/no to save
    saved_checklist_id: Optional[str] = None
    last_saved_id: Optional[str] = None
    history: list[Message] = Field(default_factory=list)

    def slots(self) -> dict[str, Optional[str]]:
        return {s: getattr(self, s) for s in SLOTS}

    # in asking order
    def missing_slots(self) -> list[str]:
        return [s for s in SLOTS if not getattr(self, s)]


class Action(BaseModel):
    kind: ActionKind
    data: dict[str, Any] = Field(default_factory=dict)


class DocDiff(BaseModel):
    required_have: list[str] = Field(default_factory=list)
    required_missing: list[str] = Field(default_factory=list)
    optional_have: list[str] = Field(default_factory=list)
    optional_missing: list[str] = Field(default_factory=list)


class SavedChecklist(BaseModel):
    checklist_id: str
    saved_at: str
    nationality: str
    destination: str
    purpose: str
    rule_id: str
    diff: DocDiff


class ServiceError(Exception):
    def __init__(self, message: str, transient: bool = True):
        super().__init__(message)
        self.transient = transient
