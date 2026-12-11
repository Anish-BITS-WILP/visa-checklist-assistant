# Terminal chat:  python -m visa_assistant.m4_response.cli [--session ID] [--provider NAME]

from __future__ import annotations

import argparse
import json
import logging
import uuid

from visa_assistant.config import Config
from visa_assistant.factory import build_assistant


def main() -> None:
    parser = argparse.ArgumentParser(description="Visa Document Checklist Assistant (CLI)")
    parser.add_argument("--session", default=None, help="session id (reuse it to resume a conversation)")
    parser.add_argument("--provider", default=None, help="override LLM_PROVIDER (e.g. heuristic)")
    parser.add_argument("--fail-save", default="", help="failure injection, e.g. error:2")
    parser.add_argument("--fail-lookup", default="", help="failure injection, e.g. error:1")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING)

    cfg = Config.from_env()
    cfg.llm_provider = args.provider or cfg.llm_provider
    cfg.fail_save = args.fail_save or cfg.fail_save
    cfg.fail_lookup = args.fail_lookup or cfg.fail_lookup
    assistant = build_assistant(cfg)
    session = args.session or f"cli-{uuid.uuid4().hex[:6]}"

    nlu = assistant.llm.name if assistant.llm else "offline rule-based (no LLM)"
    print(f"Visa Checklist Assistant | session={session} | NLU: {nlu}")
    print("Commands: /state  /reset  /quit\n")
    print("bot> " + assistant.handle(session, "hello").reply + "\n")
    while True:
        try:
            message = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if message == "/quit":
            break
        if message == "/reset":
            assistant.reset(session)
            print("bot> (session cleared)\n")
        elif message == "/state":
            state = assistant.store.load(session)
            print(json.dumps(state.model_dump(exclude={"history", "rule"}) if state else {}, indent=2), "\n")
        else:
            print("\nbot> " + assistant.handle(session, message).reply + "\n")


if __name__ == "__main__":
    main()
