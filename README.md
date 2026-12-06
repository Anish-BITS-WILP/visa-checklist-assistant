# Visa Document Checklist Assistant  -  Conversational AI Assignment 1 (Group 178, Phase I)

A task-oriented conversational assistant. The user states a goal in natural language ("I'm Indian, going to Germany
for tourism"), is guided through the missing details, can change their mind mid-conversation, and finishes with a
**confirmed, verifiable outcome** (a saved checklist with a reference ID). All data is **synthetic**; nothing here is
real visa advice. The assistant never invents rules and never claims an action the mock services did not perform.

## Quick start

```bash
pip install -r requirements.txt
cp .env.example .env                             # then put your GEMINI_API_KEY in .env

python -m visa_assistant.m4_response.cli                 # terminal chat
streamlit run visa_assistant/m4_response/ui.py           # web chat UI
```

An LLM (Gemini) does the language understanding and (optionally) rephrases simple questions. Facts always come from
templates and data.

## Which LLM?

We use **Google Gemini** (`gemini-3.1-flash-lite`, free tier). Set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` in `.env`
(get a key at aistudio.google.com/apikey). To try another Gemini model, set `GEMINI_MODEL`. `gemini-2.5-flash` returned
404 for our key, so the default is `gemini-3.1-flash-lite`.

**Why an LLM at all, and not rules or a trained classifier?**
- Users write messy free text: several details in one message ("Indian, off to Korea for a holiday"), typos, phrases
  like "business trip", and changes of mind. Regexes and keyword rules break on this. We built a rule-based extractor
  as the backup, and it is clearly the weaker one.
- A trained intent classifier needs labelled examples and retraining whenever we add something. With an LLM we only
  write a prompt and a JSON schema.
- We still keep control: the LLM only reads the message and returns JSON, which our code validates. Every decision
  (what to ask, when to look up, when to save) is made in plain code, and facts come from templates and data.

**Why Gemini and not Llama or others?**
- **Free and quick to set up.** The free tier needs no billing, and a key takes a few minutes. Claude and OpenAI are
  paid APIs.
- **Fast and reliable for our task.** It supports tool calling with our JSON schema. In our runs a call took about
  1-2 seconds, and all 29 scripted conversation turns passed with it.
- **Llama (for example through Ollama) runs on your own machine.** That needs an install, a model download and enough
  RAM or GPU. Small local models are also weaker at returning valid structured output, and it is harder for faculty to
  reproduce.
- **Trade-offs we accept.** The free tier has rate limits (we hit one while testing), and free-tier prompts may be used
  by Google. All our data is synthetic, so that is fine here.


## Architecture (one turn)

```
user msg -> [1 Extractor: LLM tool-call JSON | heuristic] -> [1 Normalizer/Validator: canonical values, invalid/ambiguous]
         -> [2 State update + dependency invalidation] -> [2 Policy: ASK | CLARIFY | RETRIEVE | CONFIRM | SAVE | REFUSE]
         -> [3 Tools: rules lookup, doc diff, FAQ retrieval, save checklist (mock, failure-injectable)]
         -> [4 Responder: templates for facts; optional LLM rephrase behind a grounding check] -> reply + save state + trace
```

## Project layout - one folder per Major module (One Module per Team member)

```
visa_assistant/
  models.py  config.py  factory.py     SHARED: data classes, settings, wiring (change together)
  m1_nlu/          Understanding the user (extractor, rule-based fallback, normalizer, LLM client)
  m2_dialogue/     Conversation logic and memory (manager, corrections, state store)
  m3_rules/        Rules, data and tools (lookup, FAQ search, save, failure injection, data/)
  m4_response/     Replies and interfaces (responder, CLI, Streamlit UI, REST API)
tests/
  m1_nlu/  m2_dialogue/  m3_rules/  m4_response/     each member's tests (+ shared fakes.py, scenarios.py)
scripts/   generate_transcripts.py, make_diagrams.py       (Member 4)     docs/   report material
```

Each folder has its own `README.md`. Fill in names, registration numbers, commits and video timestamps in
`docs/contribution_matrix.md`.


## Reproducibility record

| Item | Value |
|---|---|
| Python | 3.14 (3.10+ should work) |
| Libraries | see `requirements.txt` (pydantic 2.x, pytest 8.x, openai as the client for Gemini's endpoint, fastapi, streamlit) |
| LLM model id / provider | `gemini-3.1-flash-lite` (Google, OpenAI-compatible endpoint) |
| Temperature | 0 (`LLM_TEMPERATURE`) |
| Test workload | `tests/scenarios.py` (13 scenarios / 29 turns) + unit tests |
| Measurement procedure | `pytest -v`; `python scripts/generate_transcripts.py --llm` |
| Platform | BITS Prayogshala |

## Scope

In scope (Phase I): slot filling, multi-turn state, validation, corrections, grounded retrieval with citations,
mock lookup + write with confirmation, failure handling, review summary.
Out of scope / Phase II: multi-agent planning, security hardening (prompt-injection defences, PII), AgentOps,
evaluation with LLM-as-judge, vector DB / embeddings, MCP tool exposure.
