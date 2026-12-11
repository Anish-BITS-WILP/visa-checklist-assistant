# REST API:  uvicorn visa_assistant.m4_response.api:app --reload   (then POST /chat)

from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel, Field

from visa_assistant.factory import build_assistant

app = FastAPI(title="Visa Document Checklist Assistant", version="1.0")
_assistant = build_assistant()


class ChatIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    message: str = Field(default="", max_length=2000)


class ChatOut(BaseModel):
    reply: str
    action: str
    step: str
    slots: dict
    docs_held: list[str]
    saved_checklist_id: str | None = None


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "nlu": _assistant.llm.name if _assistant.llm else "offline"}


@app.post("/chat", response_model=ChatOut)
def chat(body: ChatIn) -> ChatOut:
    result = _assistant.handle(body.session_id, body.message)
    return ChatOut(reply=result.reply, action=result.action.kind, step=result.state.step,
                   slots=result.state.slots(), docs_held=result.state.docs_held,
                   saved_checklist_id=result.state.saved_checklist_id)


@app.delete("/sessions/{session_id}")
def delete_session(session_id: str) -> dict:
    _assistant.reset(session_id)
    return {"deleted": session_id}
