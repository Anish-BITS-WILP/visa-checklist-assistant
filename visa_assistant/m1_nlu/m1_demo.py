# Shows M1 (language understanding) on its own: input -> extractor output -> normalizer output
#
# python visa_assistant/m1_nlu/m1_demo.py          # without LLM, the rule-based extractor
# python visa_assistant/m1_nlu/m1_demo.py --llm    # with Gemini (needs GEMINI_API_KEY in .env)
#
#

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from visa_assistant.config import Config  # noqa: E402
from visa_assistant.m1_nlu.extractor import Extractor  # noqa: E402
from visa_assistant.m1_nlu.llm_client import build_llm  # noqa: E402
from visa_assistant.m1_nlu.normalizer import validate  # noqa: E402
from visa_assistant.models import SessionState  # noqa: E402

def show(title: str, data: dict) -> None:
    print(f"{title}\n{json.dumps(data, indent=2)}")


# runs one message through the extractor and normalizer and prints both
def run_one(extractor: Extractor, text: str) -> None:
    print("=" * 70)
    print(f"INPUT: {text}\n")
    extracted = extractor.extract(text, SessionState(session_id="demo"))
    show(f"EXTRACTOR OUTPUT  (source: {extractor.last_source})", extracted.model_dump())
    if extractor.last_error:
        print(f"  note: LLM failed, so the rule-based one answered -> {extractor.last_error}")
    print()
    show("NORMALIZER OUTPUT", validate(extracted).model_dump())
    print()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--llm", action="store_true", help="use Gemini instead of the rule-based extractor")
    args = parser.parse_args()

    cfg = Config.from_env() if args.llm else Config(llm_provider="heuristic")
    extractor = Extractor(build_llm(cfg))

    # input field: 
    while True:
        try:
            text = input("Your message (empty to quit): ").strip()
        except EOFError:
            break
        if not text:
            break
        run_one(extractor, text)


if __name__ == "__main__":
    main()
