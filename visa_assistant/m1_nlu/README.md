# Module 1 - NLU (understanding the user)

Turns a messy sentence into clean facts: nationality, destination, purpose, documents, intent.

| File | What it does |
|---|---|
| `extractor.py` | Asks the LLM for JSON (forced tool call). Retries once on bad output, then falls back to `heuristic.py`. Holds the system prompt. |
| `heuristic.py` | Rule-based version of the extractor (same output). Used as the fallback if the LLM fails, and in tests. |
| `normalizer.py` | Cleans values ("USA" -> United States), flags invalid/ambiguous ones, resolves replies like "the south one". |
| `llm_client.py` | Talks to Gemini (through its OpenAI-style endpoint). `build_llm()` creates the client, or returns None if there's no key. |
| `vocabulary.json` | Country names, aliases, demonyms, purposes, document labels. |

Key methods: `Extractor.extract`, `heuristic_extract`, `resolve_country`, `validate`, `match_option`, `build_llm`.
Tests: `pytest tests/m1_nlu -v`    Depends on: `models.py`, `config.py`.
