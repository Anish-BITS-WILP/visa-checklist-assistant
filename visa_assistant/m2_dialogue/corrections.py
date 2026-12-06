# Puts the checked updates into the state and throws out anything that's now stale.

from __future__ import annotations

from dataclasses import dataclass, field

from visa_assistant.models import SLOTS, SessionState, ValidationReport
from visa_assistant.m1_nlu.normalizer import doc_label


@dataclass
class Changes:
    slot_set: dict[str, str] = field(default_factory=dict)
    slot_corrected: dict[str, tuple[str, str]] = field(default_factory=dict)  # slot -> (old, new)
    docs_added: list[str] = field(default_factory=list)
    docs_removed: list[str] = field(default_factory=list)
    unknown_docs: list[str] = field(default_factory=list)

    # True if a slot got set or corrected
    @property
    def slots_changed(self) -> bool:
        return bool(self.slot_set or self.slot_corrected)

    @property
    def any(self) -> bool:
        return self.slots_changed or bool(self.docs_added or self.docs_removed)

    # the short "Updated purpose: ..." lines shown above the reply
    def ack_lines(self) -> list[str]:
        lines = [f"Updated {slot}: {old} -> {new}." for slot, (old, new) in self.slot_corrected.items()]
        lines += [f"Got it - {slot}: {value}." for slot, value in self.slot_set.items()]
        if self.docs_added:
            lines.append("Noted, you have: " + ", ".join(doc_label(d) for d in self.docs_added) + ".")
        if self.docs_removed:
            lines.append("Noted, you do NOT have: " + ", ".join(doc_label(d) for d in self.docs_removed) + ".")
        if self.unknown_docs:
            lines.append("I didn't recognise these as visa documents, so I ignored them: "
                         + ", ".join(self.unknown_docs) + ".")
        return lines


# If a slot changed, the old rule and any waiting yes/no get dropped.
# documents the user mentioned stay, and get compared against the new rule again
def apply_report(state: SessionState, report: ValidationReport) -> Changes:
    changes = Changes(unknown_docs=list(report.unknown_docs))
    for slot in SLOTS:
        new, old = getattr(report, slot), getattr(state, slot)
        if new and new != old:
            setattr(state, slot, new)
            if old:
                changes.slot_corrected[slot] = (old, new)
            else:
                changes.slot_set[slot] = new

    held = set(state.docs_held)
    changes.docs_added = [d for d in report.docs_held if d not in held]
    changes.docs_removed = [d for d in report.docs_removed if d in held]
    state.docs_held = sorted((held | set(report.docs_held)) - set(report.docs_removed))

    if changes.slots_changed:
        state.rule = None  # needs a fresh lookup for the new combo
    if changes.any:
        state.pending_confirmation = False  # an old "yes" shouldn't approve a checklist that changed
        if state.step in ("confirm", "review", "done"):
            state.step = "collect"
        if state.saved_checklist_id:
            state.last_saved_id, state.saved_checklist_id = state.saved_checklist_id, None
    return changes
