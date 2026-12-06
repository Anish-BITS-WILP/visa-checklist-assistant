# Offline extractor, no LLM needed. Also the backup, and what the tests use.

from __future__ import annotations

import re
from typing import Optional

from visa_assistant.models import ExtractionResult, SessionState
from visa_assistant.m1_nlu.normalizer import find_mentions

_ARTICLES = {"the", "a", "an"}
_NAT_CUE = re.compile(r"(citizen|national|passport|holder|resident)( of| from)?$|\bfrom$|nationality is$")
_DEST_CUE = re.compile(r"\b(to|visit|visiting|into|destination|destination is|for|in|towards)$")
_VISA_AFTER = re.compile(r"\s+(tourist\s+|student\s+|business\s+|schengen\s+)?visa")
_CAP_UNKNOWN = re.compile(
    r"\b(from|to|visit(?:ing)?|citizen of|national of|going to|travel(?:l)?ing to|"
    r"destination is|nationality is)\s+([A-Z][a-zA-Z]{2,}(?:\s[A-Z][a-zA-Z]{2,})?)"
)
_CAP_STOP = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "january",
             "february", "march", "april", "may", "june", "july", "august", "september", "october",
             "november", "december", "tomorrow", "today", "next", "the", "this", "that"}

RESTART_RE = re.compile(r"\b(start over|restart|reset|new (visa|request|checklist|query)|begin again)\b", re.I)
CONFIRM_RE = re.compile(
    r"^(yes|yep|yeah|yup|sure|ok|okay|confirm(ed)?|go ahead|please do|do it|save it|save|sounds good|"
    r"correct|try again|retry)\b.{0,40}$", re.I)
_OOS = re.compile(
    r"(\b(will|would|can|could) i (get|be) (approved|granted|accepted|the visa)\b|\bchances?\b|\bguarantee|"
    r"\bprobability\b|\bsuccess rate\b|\bget (rejected|refused)\b|\blegal advice\b|\blawyer\b|"
    r"\b(book|buy|reserve)\b.*\b(flight|ticket|hotel)s?\b|\bweather\b|\bjoke\b|\brecipe\b|\bstock\b|\bcrypto\b|"
    r"\b(submit|file) (my|the) (application|visa)\b|\bapply on my behalf\b|\bfill (in|out) (my|the) (form|application)\b)",
    re.I,
)
_DENY = re.compile(r"^(no|nope|nah|not now|not yet|cancel|stop|wait|don'?t( save)?|do not save)\b.{0,20}$", re.I)
_GREET = re.compile(r"^(hi|hello|hey|namaste|good (morning|afternoon|evening)|help|what can you do)\b", re.I)
_QUESTION_START = re.compile(r"^(what|how|when|where|which|why|do|does|can|is|are|should|will|could)\b", re.I)
_CORRECT_CUE = re.compile(r"\b(actually|instead|change|changed|make it|switch|rather|correction|not .{1,20} but)\b", re.I)
_POSSESSION = re.compile(r"\b(i have|i've got|i got|i hold|i don'?t have|i do not have|i lost)\b")

_NEG = re.compile(
    r"(do not have|don'?t have|dont have|haven'?t got|have not|haven'?t|never had|\bno\b|without|\blost\b|"
    r"\bmissing\b|not yet|\bdon'?t\b)", re.I)
_AFF = re.compile(r"\b(have|has|got|holding|hold|with|already|ready)\b", re.I)
_CLAUSE_SPLIT = re.compile(r"[,.;!?]|\bbut\b|\bhowever\b|\balthough\b", re.I)


# last few words before a spot, to guess nationality vs destination
def _prev_words(text: str, pos: int, n: int = 3) -> str:
    words = [w for w in re.findall(r"[a-z']+", text[:pos].lower()) if w not in _ARTICLES]
    return " ".join(words[-n:])


# is this doc negated in its clause? ("no photos")
def _doc_negated(text: str, start: int) -> bool:
    clause_start = 0
    for m in _CLAUSE_SPLIT.finditer(text[:start]):
        clause_start = m.end()
    segment = text[clause_start:start]
    neg_spans = [m.span() for m in _NEG.finditer(segment)]
    last_neg = max((s for s, _ in neg_spans), default=-1)
    last_aff = -1
    for m in _AFF.finditer(segment):
        if not any(a <= m.start() < b for a, b in neg_spans):  # skip the "have" inside "don't have"
            last_aff = max(last_aff, m.start())
    return last_neg > last_aff


# Guess which country is nationality and which is destination
def _extract_countries(message: str, state: Optional[SessionState]) -> dict[str, str]:
    roles: dict[str, str] = {}
    unlabeled: list[str] = []
    spans: list[tuple[int, int]] = []
    for m in find_mentions(message, "country"):
        spans.append((m.start, m.end))
        context = _prev_words(message, m.start)
        role = None
        if m.is_demonym:  # "Indian" means nationality, unless "visa" comes next ("German visa")
            role = "destination" if _VISA_AFTER.match(message[m.end:m.end + 25].lower()) else "nationality"
        elif _NAT_CUE.search(context):
            role = "nationality"
        elif _DEST_CUE.search(context):
            role = "destination"
        if role:
            roles[role] = m.raw
        else:
            unlabeled.append(m.raw)

    
    for m in _CAP_UNKNOWN.finditer(message):
        start = m.start(2)
        if any(a <= start < b for a, b in spans) or m.group(2).lower() in _CAP_STOP:
            continue
        cue = m.group(1).lower()
        role = "nationality" if cue in {"from", "citizen of", "national of", "nationality is"} else "destination"
        roles.setdefault(role, m.group(2))


    open_slots = [s for s in ("nationality", "destination") if s not in roles]
    awaiting = state.awaiting_slot if state else None
    for raw in unlabeled:
        prefer = [s for s in open_slots if not (state and getattr(state, s))] or open_slots
        if awaiting in prefer and len(unlabeled) == 1:
            slot = awaiting
        elif prefer:
            slot = prefer[0]
        else:
            break
        roles[slot] = raw
        open_slots.remove(slot)
    return roles


def heuristic_extract(message: str, state: Optional[SessionState] = None) -> ExtractionResult:
    text = message.strip()
    low = text.lower()
    ext = ExtractionResult()

    if RESTART_RE.search(low):
        ext.intent = "restart"
        return ext
    if _OOS.search(low):
        ext.intent = "out_of_scope"
        return ext

    roles = _extract_countries(text, state)
    ext.nationality, ext.destination = roles.get("nationality"), roles.get("destination")

    # "what are the photo rules?" is a question, not "I have photos"
    is_question = text.endswith("?") or bool(_QUESTION_START.match(text))
    count_docs = not is_question or bool(_POSSESSION.search(low))
    doc_mentions = find_mentions(text, "doc")
    for m in (doc_mentions if count_docs else []):
        (ext.docs_removed if _doc_negated(text, m.start) else ext.docs_held).append(m.canonical)

    doc_spans = [(m.start, m.end) for m in doc_mentions]
    for m in find_mentions(text, "purpose"):
        if any(a <= m.start < b or a < m.end <= b for a, b in doc_spans):
            continue
        ext.purpose = m.canonical
        break

    has_info = bool(ext.nationality or ext.destination or ext.purpose or ext.docs_held or ext.docs_removed)
    if CONFIRM_RE.match(text):
        ext.intent = "confirm"
    elif _DENY.match(text):
        ext.intent = "deny"
    elif not has_info and _GREET.match(text):
        ext.intent = "greet"
    elif not has_info and is_question:
        ext.intent, ext.question = "ask_question", text
    elif _CORRECT_CUE.search(low) and (ext.nationality or ext.destination or ext.purpose):
        ext.intent = "correct"
    return ext
