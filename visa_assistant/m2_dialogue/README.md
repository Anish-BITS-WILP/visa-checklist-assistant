# Module 2 - Dialogue manager (conversation logic and memory)

Decides what happens next on every message. The LLM understands; this code decides.

| File | What it does |
|---|---|
| `manager.py` | `DialogueManager.handle()` runs a whole turn. `_decide()` is the policy that picks one Action (ask, clarify, answer, present, save, refuse). |
| `corrections.py` | `apply_report()` writes new values into the state; a changed slot drops the old rule and any pending "yes", but keeps documents. |
| `state_store.py` | Saves/loads each conversation (JSON file per session, or memory for tests). |

Key methods: `handle`, `_decide`, `_resolve_pending_clarification`, `_execute_save`, `apply_report`.
Tests: `pytest tests/m2_dialogue -v`    Depends on: M1 (extract/validate), M3 (tools), M4 (responder), `models.py`.
