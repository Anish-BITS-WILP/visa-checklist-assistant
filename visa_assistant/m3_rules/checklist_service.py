# Mock "save checklist" service. Writes the confirmed checklist and returns a reference ID.
# The ID is only returned AFTER the record is safely on disk (or in memory), so the assistant
# never claims a save that didn't happen. Pass path=None to keep everything in memory (tests, demos).

from __future__ import annotations

import json
import os
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from visa_assistant.m3_rules.failure_injection import FailureInjector
from visa_assistant.models import DocDiff, Rule, SavedChecklist, ServiceError, SessionState

ID_PREFIX = "VC-"


def _new_id() -> str:
    return ID_PREFIX + uuid.uuid4().hex[:8].upper()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ChecklistService:
    def __init__(self, path: Optional[Path] = None, injector: Optional[FailureInjector] = None,
                 id_factory: Callable[[], str] = _new_id, clock: Callable[[], str] = _now):
        self.path = Path(path) if path else None
        self.injector = injector or FailureInjector()
        self._id_factory, self._clock = id_factory, clock
        self._memory: dict[str, dict] = {}
        self._lock = threading.Lock()

    # ---- storage ----
    def _read(self) -> dict[str, dict]:
        if self.path is None:
            return self._memory
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8") or "{}")
        except json.JSONDecodeError as e:
            # don't overwrite a broken file and lose earlier checklists
            raise ServiceError(f"checklist store is corrupted: {e}", transient=False) from e
        return data.get("checklists", {})

    def _write(self, records: dict[str, dict]) -> None:
        if self.path is None:
            self._memory = records
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # write to a temp file then swap, so a crash never leaves half a file
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".checklists-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"checklists": records}, f, indent=2)
            os.replace(tmp, self.path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    # ---- API ----
    # Saves and returns the record with its checklist_id. Raises ServiceError on (injected) failure.
    def save(self, rule: Rule, diff: DocDiff) -> SavedChecklist:
        self.injector.check("save")  # before touching storage: a failed save writes nothing
        with self._lock:
            try:
                records = dict(self._read())
                checklist_id = self._id_factory()
                while checklist_id in records:
                    checklist_id = self._id_factory()
                saved = SavedChecklist(
                    checklist_id=checklist_id, saved_at=self._clock(),
                    nationality=rule.nationality, destination=rule.destination, purpose=rule.purpose,
                    rule_id=rule.rule_id, diff=diff.model_copy(deep=True),
                )
                records[checklist_id] = saved.model_dump()
                self._write(records)
            except OSError as e:
                raise ServiceError(f"could not write checklist: {e}", transient=True) from e
        return saved

    # Convenience for the dialogue manager: save straight from the session.
    def save_from_state(self, state: SessionState, diff: DocDiff) -> SavedChecklist:
        if state.rule is None:
            raise ValueError("cannot save: the session has no rule yet")
        return self.save(state.rule, diff)

    def get(self, checklist_id: str) -> Optional[SavedChecklist]:
        record = self._read().get((checklist_id or "").strip().upper())
        return SavedChecklist.model_validate(record) if record else None

    # True only if this ID really exists in the store (the "verifiable outcome").
    def verify(self, checklist_id: str) -> bool:
        return self.get(checklist_id) is not None

    def list(self) -> list[SavedChecklist]:
        return [SavedChecklist.model_validate(r) for r in self._read().values()]
