# Where sessions live. The LLM forgets everything, so we keep each chat's state.

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional, Protocol

from visa_assistant.models import SessionState


class StateStore(Protocol):
    def load(self, session_id: str) -> Optional[SessionState]: ...
    def save(self, state: SessionState) -> None: ...
    def delete(self, session_id: str) -> None: ...


class InMemoryStore:
    def __init__(self) -> None:
        self._data: dict[str, str] = {}

    # None if we don't know the session
    def load(self, session_id: str) -> Optional[SessionState]:
        raw = self._data.get(session_id)
        return SessionState.model_validate_json(raw) if raw else None

    def save(self, state: SessionState) -> None:
        self._data[state.session_id] = state.model_dump_json()

    def delete(self, session_id: str) -> None:
        self._data.pop(session_id, None)


# One json file per session, so chats survive a restart
class JsonFileStore:
    def __init__(self, directory: Path) -> None:
        self.dir = Path(directory) / "sessions"
        self.dir.mkdir(parents=True, exist_ok=True)

    def _path(self, session_id: str) -> Path:
        return self.dir / (re.sub(r"[^A-Za-z0-9_.-]", "_", session_id) + ".json")

    # missing or broken file = fresh session
    def load(self, session_id: str) -> Optional[SessionState]:
        path = self._path(session_id)
        if not path.exists():
            return None
        try:
            return SessionState.model_validate_json(path.read_text())
        except ValueError:
            return None

    def save(self, state: SessionState) -> None:
        self._path(state.session_id).write_text(state.model_dump_json(indent=2))

    def delete(self, session_id: str) -> None:
        self._path(session_id).unlink(missing_ok=True)
