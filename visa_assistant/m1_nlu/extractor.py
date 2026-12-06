# Asks the LLM what the user meant. One retry, then the rule-based fallback.

from __future__ import annotations

import json
import logging
from typing import Optional

from pydantic import ValidationError

from visa_assistant.m1_nlu.llm_client import LLMClient
from visa_assistant.models import ExtractionResult, SessionState
from visa_assistant.m1_nlu.heuristic import heuristic_extract

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are the language-understanding component of a visa-document-checklist assistant.
Read ONE user message (plus the current conversation state) and return structured data via the tool.

Rules:
- Extract only what the user said in THIS message. If a field is not mentioned, return null / empty. NEVER guess.
- nationality = the country of the traveller's passport (e.g. "I'm Indian" -> "India").
- destination = the country the user wants to visit.
- purpose = why they travel: tourist, business, student, work, medical or transit (use the user's own word if unsure).
- docs_held = documents the user says they HAVE. docs_removed = documents they say they do NOT have / lost.
- If the user changes an earlier answer ("actually make it a business trip"), return the NEW value and intent "correct".
- If the user answers a clarification (state.pending_clarification), return the chosen value in that slot.
- Short replies: if state.awaiting_slot is set, a bare value belongs to that slot.
- intent: provide_info | correct | confirm (yes/save/go ahead) | deny (no/cancel) | ask_question | greet |
  out_of_scope (visa approval chances, legal advice, booking flights/hotels, unrelated chat) | restart.
- "try again" / "retry" after an error means intent confirm. restart is ONLY for an explicit request to start over / reset / new checklist.
- For ask_question, copy the question into `question`.
Return raw strings as the user wrote them for countries (e.g. "UK", "Korea"); do not resolve ambiguity yourself."""


# the schema we give the LLM as its tool
def _tool_schema() -> dict:
    schema = ExtractionResult.model_json_schema()
    schema.pop("title", None)
    return schema


class Extractor:
    def __init__(self, llm: Optional[LLMClient]):
        self.llm = llm
        self.last_source = "heuristic"
        self.last_error: Optional[str] = None

    # One retry if the output is bad, then the rule-based one.
    def extract(self, message: str, state: SessionState) -> ExtractionResult:
        self.last_error = None
        if self.llm is None:
            self.last_source = "heuristic"
            return heuristic_extract(message, state)

        context = {
            "current_state": state.slots(),
            "docs_held": state.docs_held,
            "awaiting_slot": state.awaiting_slot,
            "pending_clarification": state.pending_clarification,
            "pending_confirmation": state.pending_confirmation,
        }
        user = f"STATE: {json.dumps(context)}\nUSER MESSAGE: {message}"
        error: Optional[str] = None
        for _ in range(2):
            prompt = user if error is None else f"{user}\n\nYour previous output was invalid: {error}\nTry again."
            try:
                raw = self.llm.structured(SYSTEM_PROMPT, prompt, "record_extraction", _tool_schema())
                result = ExtractionResult.model_validate(raw)
                self.last_source = f"llm:{self.llm.name}"
                return result
            except (ValidationError, ValueError, KeyError) as e:
                error = str(e)[:300]  # bad output: try again and say what was wrong
            except Exception as e:
                error = f"{type(e).__name__}: {e}"[:300]  # network / key / rate limit problem, retrying won't help
                break
        log.warning("LLM extraction failed (%s); using rule-based extractor", error)
        self.last_error, self.last_source = error, "heuristic-fallback"
        return heuristic_extract(message, state)
