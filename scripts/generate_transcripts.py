# Runs every scenario and writes docs/transcripts.md and docs/test_report.md
#
# python scripts/generate_transcripts.py          # offline, same result every time
# python scripts/generate_transcripts.py --llm    # use the LLM from .env to understand

from __future__ import annotations

import argparse
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.scenarios import SCENARIOS  # noqa: E402
from visa_assistant.config import Config  # noqa: E402
from visa_assistant.factory import build_assistant  # noqa: E402
from visa_assistant.m3_rules.failure_injection import FailureInjector  # noqa: E402


def expectation(must: list[str], must_not: list[str]) -> str:
    parts = [f"contains `{n}`" for n in must] + [f"NOT `{n}`" for n in must_not]
    return "; ".join(parts).replace("|", "/")


# runs one scenario, returns its transcript, report rows and pass count
def run_scenario(sc: dict, use_llm: bool, delay: float) -> tuple[list[str], list[str], int, int]:
    injector = FailureInjector()
    cfg = Config.from_env() if use_llm else Config(llm_provider="heuristic")
    cfg.state_backend = "memory"
    cfg.use_llm_responses = False  # same wording every time, we're testing understanding not phrasing
    assistant = build_assistant(cfg, injector=injector, use_llm_factory=use_llm)

    transcript = [f"\n## {sc['id']} - {sc['title']}\n"]
    rows, passed = [], 0
    for i, (message, must, must_not) in enumerate(sc["turns"]):
        if sc.get("arm") and sc["arm"][0] == i:
            injector.arm(*sc["arm"][1:])
            transcript.append(f"_(failure injected: {sc['arm'][1]} service -> {sc['arm'][2]} x{sc['arm'][3]})_\n")
        if use_llm:
            time.sleep(delay)  # slow down so we don't hit the free tier limit
        result = assistant.handle(f"s-{sc['id']}", message)
        ok = all(n in result.reply for n in must) and not any(n in result.reply for n in must_not)
        passed += ok
        trace = result.trace
        transcript.append(f"**User:** {message!r}\n\n```text\n{result.reply}\n```\n"
                          f"<sub>intent={trace['intent']} action={trace['action']} step={trace['step']} "
                          f"extractor={trace['extractor']}</sub>\n")
        rows.append(f"| {sc['id']}.{i + 1} | {message.strip()!r} | {expectation(must, must_not)} | "
                    f"{trace['action']} | {'PASS' if ok else 'FAIL'} |")
    return transcript, rows, passed, len(sc["turns"])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--llm", action="store_true", help="use the LLM from .env for understanding")
    parser.add_argument("--delay", type=float, default=4.0, help="seconds between turns in --llm mode")
    args = parser.parse_args()

    now = datetime.now(timezone.utc)
    mode = "configured LLM" if args.llm else "offline rule-based"
    transcripts = ["# Conversation transcripts\n",
                   f"Generated {now.isoformat(timespec='seconds')} | Python {platform.python_version()} | NLU: {mode}\n"]
    rows, passed, total = [], 0, 0
    for scenario in SCENARIOS:
        t, r, p, n = run_scenario(scenario, args.llm, args.delay)
        transcripts += t
        rows += r
        passed, total = passed + p, total + n

    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "transcripts.md").write_text("\n".join(transcripts))
    report = ["# Test execution report\n",
              f"{passed}/{total} scripted turns passed. Run date: {now.date()}. Mode: {mode}, template replies.\n",
              "Automated suite: `pytest -v`. Scenario tables below come from `tests/scenarios.py`.\n",
              "| Test | User input | Expected | Actual action | Result |", "|---|---|---|---|---|", *rows]
    (docs / "test_report.md").write_text("\n".join(report) + "\n")
    print(f"{passed}/{total} turns passed -> docs/transcripts.md, docs/test_report.md")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
