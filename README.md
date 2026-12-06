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
