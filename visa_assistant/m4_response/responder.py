# Builds the reply text. Facts always come from templates and tool data;
# the LLM may only reword simple questions, and only if a check says it didn't add or drop anything.

from __future__ import annotations

import logging
import re
from typing import Optional

from visa_assistant.m1_nlu.llm_client import LLMClient
from visa_assistant.models import Action, DocDiff, SessionState
from visa_assistant.m1_nlu.normalizer import country_names, doc_label, doc_labels

log = logging.getLogger(__name__)

SLOT_QUESTIONS = {
    "nationality": "Which country's passport do you hold (your nationality)?",
    "destination": "Which country do you want to travel to?",
    "purpose": "What is the purpose of your trip - tourist, business or student?",
}
SLOT_NAMES = {"nationality": "nationality", "destination": "destination", "purpose": "purpose of travel"}
CONFIRM_Q = ("Shall I save this checklist? (yes / no) "
             "You can also tell me which documents you already have, or change any detail.")
DONE_Q = "Is there anything you'd like to change? You can update any detail, or say 'start over' for a new checklist."

# Only these can be reworded by the LLM. Checklists, IDs and errors never are.
REPHRASE_KINDS = {"ASK_SLOT"}
REPHRASE_SYSTEM = (
    "Rewrite the assistant message so it sounds natural, friendly and concise. Keep every fact, option name, "
    "bracketed citation and number EXACTLY as given. Do not add any new facts, countries, documents, numbers "
    "or promises. Keep any question the message asks. Return only the rewritten message."
)


def nudge(state: SessionState) -> str:
    pending = state.pending_clarification
    if pending:
        return f"Which {SLOT_NAMES[pending['slot']]} do you mean: " + " or ".join(pending["options"]) + "?"
    missing = state.missing_slots()
    if missing:
        return SLOT_QUESTIONS[missing[0]]
    if state.pending_confirmation:
        return CONFIRM_Q
    return DONE_Q if state.step == "done" else "Tell me if you want to change anything."


# the checklist text, documents ticked or missing, plus the source
def _checklist_block(state: SessionState, diff: DocDiff) -> str:
    rule = state.rule
    lines = [f"Visa document checklist for a traveller from {state.nationality} to "
             f"{state.destination} ({state.purpose}) [{rule.rule_id}]", "", "Required documents:"]
    lines += [f"  [x] {doc_label(d)}" for d in diff.required_have]
    lines += [f"  [ ] {doc_label(d)}  <- MISSING" for d in diff.required_missing]
    if rule.optional_docs:
        lines += ["", "Optional / helpful:"]
        lines += [f"  [x] {doc_label(d)}" for d in diff.optional_have]
        lines += [f"  [ ] {doc_label(d)}" for d in diff.optional_missing]
    missing = len(diff.required_missing)
    summary = f" - still missing {missing}." if missing else " - nothing required is missing."
    lines += ["", f"You have {len(diff.required_have)} of {len(rule.required_docs)} required documents" + summary,
              f"Typical processing time: about {rule.processing_days} working days. {rule.notes}".strip(),
              f"Source: {rule.source} [{rule.rule_id}]"]
    return "\n".join(lines)


class Responder:
    def __init__(self, llm: Optional[LLMClient] = None, use_llm: bool = True):
        self.llm = llm
        self.use_llm = use_llm and llm is not None

    # Reword with the LLM only if the grounding check is happy
    def render(self, action: Action, state: SessionState) -> str:
        text = self._template(action, state)
        if self.use_llm and action.kind in REPHRASE_KINDS:
            try:
                rewritten = self.llm.text(REPHRASE_SYSTEM, text)
                if rewritten and grounded(text, rewritten):
                    return rewritten
                log.info("LLM rephrase rejected by grounding check; using template")
            except Exception as e:  # wording should never break a turn
                log.warning("LLM rephrase failed (%s); using template", e)
        return text

    def _template(self, action: Action, state: SessionState) -> str:
        data, kind = action.data, action.kind
        ack = "\n".join(data.get("ack", []))
        pre = ack + "\n\n" if ack else ""

        if kind == "GREET":
            return ("Hello! I'm the Visa Document Checklist assistant. Tell me your nationality, the country you want "
                    "to visit and why (tourist, business or student), and I'll list the documents the sample visa "
                    "rules require and which ones you're still missing.\n\n" + nudge(state))
        if kind == "RESTARTED":
            return "Okay, starting fresh - nothing from the earlier conversation is kept.\n\n" + SLOT_QUESTIONS["nationality"]
        if kind == "ASK_SLOT":
            return pre + SLOT_QUESTIONS[data["slot"]]
        if kind == "CLARIFY":
            return (pre + f"'{data['raw']}' could mean more than one {SLOT_NAMES[data['slot']]}. "
                    "Which one do you mean: " + " or ".join(data["options"]) + "?")
        if kind == "INVALID_VALUE":
            supported = data["supported"]
            hint = {"nationality": supported["nationalities"], "destination": supported["destinations"],
                    "purpose": supported["purposes"]}[data["slot"]]
            return (pre + f"Sorry, I don't recognise '{data['raw']}' as a valid {SLOT_NAMES[data['slot']]}. "
                    f"I currently have sample rules for: {', '.join(hint)}.\n\n{SLOT_QUESTIONS[data['slot']]}")
        if kind == "PRESENT_CHECKLIST":
            return pre + _checklist_block(state, data["diff"]) + "\n\n" + CONFIRM_Q
        if kind == "NO_RULE":
            nf = data["not_found"]
            msg = (f"I don't have sample rules for a traveller from {nf.nationality} to {nf.destination} for "
                   f"{nf.purpose}, so I can't build a checklist for that combination - I won't guess.")
            if nf.other_purposes:
                msg += f" For {nf.nationality} -> {nf.destination} I do have: {', '.join(nf.other_purposes)}."
            elif nf.other_destinations:
                msg += f" For {nf.nationality} passports I have rules for: {', '.join(nf.other_destinations)}."
            else:
                msg += f" I only have rules for these nationalities: {', '.join(nf.supported_nationalities)}."
            return pre + msg + " You can change the destination, purpose or nationality."
        if kind == "SERVICE_ERROR":
            return (pre + "Sorry - the visa rules service is not responding right now, so I can't fetch your "
                    "checklist (nothing has been saved). Please say 'try again' in a moment.")
        if kind == "SAVED":
            rec = data["record"]
            have, missing = len(rec.diff.required_have), [doc_label(d) for d in rec.diff.required_missing]
            tail = "Still to collect: " + "; ".join(missing) + "." if missing else "You have all required documents."
            return (f"Done - your checklist has been saved.\n"
                    f"  Reference ID : {rec.checklist_id}\n"
                    f"  Route        : {rec.nationality} -> {rec.destination} ({rec.purpose}) [{rec.rule_id}]\n"
                    f"  Saved at     : {rec.saved_at}\n"
                    f"  Have {have} / {have + len(missing)} required documents. {tail}\n\n"
                    "This is a sample (synthetic) checklist, not an actual visa application.")
        if kind == "SAVE_FAILED":
            return (f"I could NOT save your checklist - the checklist service failed ({data['error']}). "
                    "Nothing was saved. Say 'try again' to retry, or 'no' to cancel.")
        if kind == "CONFIRM_DECLINED":
            return ("Okay, I have not saved anything. Tell me what to change (a detail or the documents you have), "
                    "or say 'start over'.")
        if kind == "NOTHING_TO_CONFIRM":
            return "There's nothing waiting for confirmation right now.\n\n" + nudge(state)
        if kind == "ANSWER_QUESTION":
            return f"{data['answer'].text}\n(Source: {data['answer'].source})\n\n{nudge(state)}"
        if kind == "NO_ANSWER":
            return ("I couldn't find that in my sample visa guide, so I won't guess. I can answer questions about "
                    "processing time, passport validity, photographs, insurance, bank statements, translations, "
                    "appointments, fees, validity and accommodation.\n\n" + nudge(state))
        if kind == "REFUSE":
            return (pre + "I can't predict whether a visa would be approved, give legal advice, or book/submit "
                    "anything - I can only list which documents the sample rules require.\n\n" + nudge(state))
        if kind == "SUMMARY":
            return f"Your checklist is already saved (ID {state.saved_checklist_id}).\n\n" + nudge(state)
        if kind == "FALLBACK":
            reason = data.get("reason")
            if reason == "empty":
                return "I didn't receive a message. " + nudge(state)
            if reason == "deny_without_context":
                return "Okay. " + nudge(state)
            return (pre if ack else "Sorry, I didn't catch that. ") + nudge(state)
        return nudge(state)


_known_terms_cache: list[str] = []


# words the LLM must not add or drop when rewording
def _known_terms() -> list[str]:
    if not _known_terms_cache:
        _known_terms_cache.extend(t.lower() for t in country_names() + doc_labels())
    return _known_terms_cache


# True if the reworded text didn't add or drop a country, document, citation, number or quoted value.
def grounded(original: str, rewritten: str) -> bool:
    before, after = original.lower(), rewritten.lower()
    if any((term in before) != (term in after) for term in _known_terms()):
        return False
    if set(re.findall(r"\[[^\]]+\]", original)) != set(re.findall(r"\[[^\]]+\]", rewritten)):
        return False
    if not set(re.findall(r"\d+", rewritten)) <= set(re.findall(r"\d+", original)):
        return False
    quoted = re.findall(r"(?<![\w])'([^']+)'(?![\w])", original)
    return all(q.lower() in after for q in quoted)
