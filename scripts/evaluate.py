# Project-wide evaluation metric: end-to-end task success rate.
# A scenario counts as successful only if EVERY turn gives the expected action text and nothing forbidden
# (right checklist, no unconfirmed save, no invented rule, honest failure messages, ...).
#
# python scripts/evaluate.py          # offline, rule-based understanding
# python scripts/evaluate.py --llm    # Gemini for understanding (needs GEMINI_API_KEY in .env)

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.scenarios import SCENARIOS  # noqa: E402
from visa_assistant.config import Config  # noqa: E402
from visa_assistant.factory import build_assistant  # noqa: E402
from visa_assistant.m3_rules.failure_injection import FailureInjector  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--llm", action="store_true")
    parser.add_argument("--delay", type=float, default=4.0, help="seconds between turns in --llm mode")
    args = parser.parse_args()

    done = 0
    for sc in SCENARIOS:
        injector = FailureInjector()
        cfg = Config.from_env() if args.llm else Config(llm_provider="heuristic")
        cfg.state_backend, cfg.use_llm_responses = "memory", False
        assistant = build_assistant(cfg, injector=injector, use_llm_factory=args.llm)
        ok_all, failed = True, []
        for i, (msg, must, must_not) in enumerate(sc["turns"]):
            if sc.get("arm") and sc["arm"][0] == i:
                injector.arm(*sc["arm"][1:])
            if args.llm:
                time.sleep(args.delay)
            reply = assistant.handle(f"e-{sc['id']}", msg).reply
            if not (all(n in reply for n in must) and not any(n in reply for n in must_not)):
                ok_all = False
                failed.append(f"turn {i + 1}: {msg!r}")
        done += ok_all
        print(f"{'PASS' if ok_all else 'FAIL'}  {sc['id']:4s} {sc['title']}")
        for f in failed:
            print(f"        {f}")

    print(f"\nEnd-to-end task success rate ({'LLM' if args.llm else 'rule-based'}): "
          f"{done}/{len(SCENARIOS)} = {done / len(SCENARIOS):.0%}")


if __name__ == "__main__":
    main()
