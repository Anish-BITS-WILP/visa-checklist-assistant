# Talks to Gemini. Everything else in the app only sees structured() and text().

from __future__ import annotations

import json
import os
from typing import Optional, Protocol

from visa_assistant.config import Config

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"


class LLMClient(Protocol):
    name: str

    #used for returning a proper structured format that can be used by the system as an input
    def structured(self, system: str, user: str, tool_name: str, schema: dict) -> dict: ...

    #used when The LLM is used to ask follow up questions to the user and the rLLM response needs to be natural language
    def text(self, system: str, user: str) -> str: ...


class GeminiClient:
    # max_retries = wait and retry on rate limits (429)
    def __init__(self, model: str, temperature: float = 0.0, api_key: Optional[str] = None):
        from openai import OpenAI

        self._client = OpenAI(api_key=api_key, base_url=GEMINI_BASE_URL, max_retries=6)
        self.model, self.temperature = model, temperature
        self.name = f"gemini:{model}"

    # Forces a function call, returns its json arguments.
    def structured(self, system: str, user: str, tool_name: str, schema: dict) -> dict:
        resp = self._client.chat.completions.create(
            model=self.model, temperature=self.temperature,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            tools=[{"type": "function", "function": {
                "name": tool_name, "description": "Return the structured result.", "parameters": schema}}],
            tool_choice={"type": "function", "function": {"name": tool_name}},
        )
        calls = resp.choices[0].message.tool_calls
        if not calls:
            raise ValueError("model returned no tool call")
        return json.loads(calls[0].function.arguments)

    def text(self, system: str, user: str) -> str:
        resp = self._client.chat.completions.create(
            model=self.model, temperature=self.temperature,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        return (resp.choices[0].message.content or "").strip()


# If No key (or LLM_PROVIDER=heuristic) then no LLM and then the rule-based extractor is used instead
def build_llm(cfg: Config) -> Optional[LLMClient]:
    api_key = os.environ.get("GEMINI_API_KEY")
    if cfg.llm_provider == "heuristic" or not api_key:
        return None
    return GeminiClient(cfg.gemini_model, cfg.temperature, api_key)
