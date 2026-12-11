# Module 4 - Replies and interfaces

What the user sees and how they talk to the assistant.

| File | What it does |
|---|---|
| `responder.py` | Builds reply text from templates. `grounded()` lets the LLM rephrase only the simple "ask for a detail" question, and only if it adds/drops no facts. |
| `cli.py` | Terminal chat: `python -m visa_assistant.m4_response.cli` (`--verbose`, `--fail-save error:2`). |
| `ui.py` | Streamlit web chat: `streamlit run visa_assistant/m4_response/ui.py` |
| `api.py` | REST API: `uvicorn visa_assistant.m4_response.api:app` then `POST /chat`. |

Key methods: `Responder.render`, `_template`, `grounded`, `nudge`.

Tests: `pytest tests/m4_response -v`    Depends on: M1 (document labels, LLM client), `models.py`.
