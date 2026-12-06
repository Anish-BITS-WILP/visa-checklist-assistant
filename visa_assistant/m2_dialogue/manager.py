# Runs the conversation. The LLM only understands and phrases things; every decision is made here.

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any, Optional

from visa_assistant.m4_response.responder import Responder
from visa_assistant.m3_rules.retriever import Retriever
from visa_assistant.models import Action, ExtractionResult, Message, ServiceError, SessionState, ValidationReport
from visa_assistant.m1_nlu.extractor import Extractor
from visa_assistant.m1_nlu.heuristic import CONFIRM_RE, RESTART_RE
from visa_assistant.m1_nlu.normalizer import match_option, validate
from visa_assistant.m3_rules.checklist_service import ChecklistService
from visa_assistant.m3_rules.rules_lookup import NotFound, RulesService, diff_documents
from visa_assistant.m2_dialogue.corrections import Changes, apply_report
from visa_assistant.m2_dialogue.state_store import StateStore

log = logging.getLogger(__name__)

MAX_INPUT_CHARS = 1000
MAX_HISTORY = 40


@dataclass
class TurnResult:
    reply: str
    action: Action
    state: SessionState
    trace: dict[str, Any]


class DialogueManager:
    def __init__(self, extractor: Extractor, rules: RulesService, checklists: ChecklistService,
                 retriever: Retriever, responder: Responder, store: StateStore):
        self.extractor, self.rules, self.checklists = extractor, rules, checklists
        self.retriever, self.responder, self.store = retriever, responder, store

    # one user message in, one reply out
    def handle(self, session_id: str, message: str) -> TurnResult:
        started = time.perf_counter()
        state = self.store.load(session_id) or SessionState(session_id=session_id)
        message = (message or "").strip()[:MAX_INPUT_CHARS]
        ext = ExtractionResult()

        if not message:
            action = Action(kind="FALLBACK", data={"reason": "empty"})
        else:
            state.history.append(Message(role="user", content=message))
            ext = self.extractor.extract(message, state)
            if ext.intent == "restart" and not RESTART_RE.search(message):
                # don't let the LLM wipe a session on its own ("try again" is not "start over")
                ext.intent = "confirm" if CONFIRM_RE.match(message) else "provide_info"
            report = validate(ext)
            self._resolve_pending_clarification(state, message, report)
            if ext.intent == "restart":
                state = SessionState(session_id=session_id, history=state.history)
                action = Action(kind="RESTARTED")
            else:
                changes = apply_report(state, report)
                action = self._decide(state, ext, report, changes)

        reply = self.responder.render(action, state)
        state.history = (state.history + [Message(role="assistant", content=reply)])[-MAX_HISTORY:]
        self.store.save(state)
        trace = {
            "session_id": session_id, "intent": ext.intent, "extractor": self.extractor.last_source,
            "action": action.kind, "step": state.step, "slots": state.slots(), "docs_held": state.docs_held,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        }
        log.info("turn %s", trace)
        return TurnResult(reply=reply, action=action, state=state, trace=trace)

    def reset(self, session_id: str) -> None:
        self.store.delete(session_id)

    # if we asked "South or North Korea?", turn a reply like "the south one" into the answer for that slot
    @staticmethod
    def _resolve_pending_clarification(state: SessionState, message: str, report: ValidationReport) -> None:
        pending = state.pending_clarification
        if not pending:
            return
        slot = pending["slot"]
        if getattr(report, slot) is None:
            choice = match_option(message, pending["options"])
            if choice:
                setattr(report, slot, choice)
                report.issues = [i for i in report.issues if i.slot != slot]
        if getattr(report, slot):
            state.pending_clarification = None

    # only returns something if the lookup failed
    def _lookup(self, state: SessionState) -> Optional[Action]:
        try:
            result = self.rules.lookup(state.nationality, state.destination, state.purpose)
        except ServiceError as e:
            return Action(kind="SERVICE_ERROR", data={"error": str(e)})
        if isinstance(result, NotFound):
            return Action(kind="NO_RULE", data={"not_found": result})
        state.rule = result
        return None

    def _present(self, state: SessionState, ack: list[str]) -> Action:
        state.pending_confirmation, state.step, state.awaiting_slot = True, "confirm", None
        return Action(kind="PRESENT_CHECKLIST",
                      data={"ack": ack, "diff": diff_documents(state.rule, state.docs_held)})

    # one retry, but only for temporary failures
    def _save_with_retry(self, state: SessionState):
        error: Optional[ServiceError] = None
        for _ in range(2):
            try:
                return self.checklists.save(state)
            except ServiceError as e:
                error = e
                if not e.transient:
                    break
        raise error

    # if it fails, keep the confirmation open so they can say "try again"
    def _execute_save(self, state: SessionState) -> Action:
        try:
            record = self._save_with_retry(state)
        except ServiceError as e:
            return Action(kind="SAVE_FAILED", data={"error": str(e)})
        state.saved_checklist_id = state.last_saved_id = record.checklist_id
        state.pending_confirmation, state.step = False, "done"
        return Action(kind="SAVED", data={"record": record})

    # The policy. Order matters, first match wins.
    def _decide(self, state: SessionState, ext: ExtractionResult, report: ValidationReport,
                changes: Changes) -> Action:
        ack = changes.ack_lines()

        # value unknown or ambiguous: ask about exactly that
        if report.issues:
            issue = report.issues[0]
            state.awaiting_slot = issue.slot
            if issue.kind == "ambiguous":
                state.pending_clarification = {"slot": issue.slot, "options": issue.options}
                return Action(kind="CLARIFY", data={"ack": ack, "slot": issue.slot, "raw": issue.raw,
                                                    "options": issue.options})
            return Action(kind="INVALID_VALUE", data={"ack": ack, "slot": issue.slot, "raw": issue.raw,
                                                      "supported": self.rules.supported()})

        if ext.intent == "out_of_scope":
            return Action(kind="REFUSE", data={"ack": ack})

        # questions come from the FAQ, with a source
        if ext.intent == "ask_question" and not changes.any:
            answer = self.retriever.answer(ext.question or "", state)
            return Action(kind="ANSWER_QUESTION", data={"answer": answer}) if answer else Action(kind="NO_ANSWER")
        if ext.intent == "greet" and not changes.any:
            return Action(kind="GREET")

        # yes/no only counts if nothing else changed in this message
        retry_lookup = not state.missing_slots() and state.rule is None
        if not changes.any:
            if ext.intent == "confirm" and not retry_lookup:
                if state.pending_confirmation and state.rule:
                    return self._execute_save(state)
                return Action(kind="NOTHING_TO_CONFIRM")
            if ext.intent == "deny":
                if state.pending_confirmation:
                    state.pending_confirmation, state.step = False, "review"
                    return Action(kind="CONFIRM_DECLINED")
                return Action(kind="FALLBACK", data={"reason": "deny_without_context"})

        # otherwise move on: ask for a missing slot, or look up and show the checklist
        missing = state.missing_slots()
        if missing:
            if not changes.any:
                return Action(kind="FALLBACK", data={"reason": "not_understood", "ack": ack})
            state.awaiting_slot = missing[0]
            return Action(kind="ASK_SLOT", data={"ack": ack, "slot": missing[0]})

        fetched = state.rule is None
        if fetched:
            failure = self._lookup(state)
            if failure:
                failure.data["ack"] = ack
                return failure
        if changes.any or fetched:
            return self._present(state, ack)
        if state.step == "done":
            return Action(kind="SUMMARY", data={"diff": diff_documents(state.rule, state.docs_held)})
        return Action(kind="FALLBACK", data={"reason": "not_understood", "ack": ack})
