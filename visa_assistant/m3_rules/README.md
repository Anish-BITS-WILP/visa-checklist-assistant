# Module 3 - Rules and tools

Looks up the visa rules, finds missing documents, answers FAQs and saves the checklist. These are the "tools"
the dialogue manager (M2) calls. They only return what is in our data files; they never invent a rule or an answer,
and a save only reports an ID after the record is really stored. All data is **synthetic**.

| File | What it does |
|---|---|
| `rules_lookup.py` | `RulesService.lookup(nationality, destination, purpose)` returns the `Rule` or `None` (no rule, so M2 goes to NO_RULE). `diff_documents(rule, docs_held)` / `RulesService.diff` builds the `DocDiff` (have / missing, required / optional, in the rule's order). `purposes_for()` suggests alternatives. |
| `retriever.py` | FAQ search with TF-IDF (no embeddings). `Retriever.answer(question, destination, purpose)` returns a `FaqHit` with `faq_id`, `answer`, `source`, `score` and a ready-made `citation`, or `None` below `MIN_SCORE` (so M2 goes to NO_ANSWER). Destination/purpose context re-ranks scoped entries. |
| `checklist_service.py` | Mock save. `ChecklistService.save(rule, diff)` returns a `SavedChecklist` with an ID like `VC-1A2B3C4D`. Writes atomically to `data/saved_checklists.json`, or keeps it in memory if `path=None`. `get()`, `verify()`, `list()`, `save_from_state()`. |
| `failure_injection.py` | Fake outages. `FailureInjector.from_config(FAIL_LOOKUP, FAIL_SAVE)`. Specs: `error`, `error:2`, `timeout:1`, `fatal`, `error:*`. Every service calls `check()` before doing anything, so a failed call changes nothing. |
| `data/visa_rules.json` | 708 synthetic rules: 10 nationalities x 12 destinations x 6 purposes (minus own country). Doc IDs, countries and purposes match `m1_nlu/vocabulary.json`. |
| `data/build_rules.py` | Rebuilds `visa_rules.json` (`python -m visa_assistant.m3_rules.data.build_rules`). Shows how every rule is made: purpose base docs + destination tweaks + visa-free / ETA exemptions. |
| `data/faq.json` | 30 synthetic FAQ entries, each with an ID and source for citations. |

## Errors (what M2 should do)

| Situation | What M3 does | Suggested action |
|---|---|---|
| No rule for the trip | `lookup()` returns `None` | `NO_RULE` (offer `purposes_for()` if not empty) |
| Lookup/save failure injected | raises `ServiceError` (`.transient` True for error/timeout) | `SERVICE_ERROR` / `SAVE_FAILED`, offer retry if transient |
| Saved checklist file is corrupt | raises `ServiceError(transient=False)`, file left untouched | `SAVE_FAILED`, no retry |
| No FAQ above threshold | `answer()` returns `None` | `NO_ANSWER` |

## Example

```python
from visa_assistant.m3_rules import ChecklistService, Retriever, RulesService

rules = RulesService()
rule = rules.lookup("India", "Germany", "tourist")           # R-IN-DE-TOU
diff = rules.diff(rule, ["passport", "photos"])              # required_missing: application_form, itinerary, ...
saved = ChecklistService(None).save(rule, diff)              # saved.checklist_id -> "VC-...."
hit = Retriever().answer("how much insurance?", destination="Germany")   # hit.citation -> "[FAQ-03] ..."
```

Key methods: `RulesService.lookup`, `diff_documents`, `Retriever.answer`, `ChecklistService.save`, `FailureInjector.check`.
Tests: `pytest tests/m3_rules -v`    Depends on: `models.py`, `config.py` (tests also read M1's `vocabulary.json`).
