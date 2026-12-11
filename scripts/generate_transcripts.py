# Runs every scenario and writes docs/transcripts.md and docs/test_report.md
#
# python scripts/generate_transcripts.py          # offline, same result every time
# python scripts/generate_transcripts.py --llm    # use the LLM from .env to understand

from __future__ import annotations

import argparse
import platform
import sys
import textwrap
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.scenarios import SCENARIOS  # noqa: E402
from visa_assistant.config import Config  # noqa: E402
from visa_assistant.factory import build_assistant  # noqa: E402
from visa_assistant.m3_rules.failure_injection import FailureInjector  # noqa: E402


# a short version of the reply for the table: first line, the "You have X of Y" line and the closing question
def short_reply(reply: str, limit: int = 230) -> str:
    lines = [ln.strip() for ln in reply.splitlines() if ln.strip()]
    lines = [ln for ln in lines if not ln.startswith("Got it - ")] or lines  # skip "Got it - nationality: ..." echoes
    if not lines:
        return "(empty)"
    picked = [lines[0]]
    picked += [ln for ln in lines[1:] if ln.startswith(("Visa document checklist", "You have "))]
    last = lines[-1]
    if last.startswith("Shall I save"):
        picked.append(last.split("?")[0] + "?")  # drop the long "you can also..." tail
    elif len(lines) > 1 and last.endswith("?") and last not in picked:
        picked.append(last)
    if len(picked) == 1 and len(lines) > 1:
        picked.append(lines[1])
    text = " / ".join(picked).replace("|", "/")
    return text if len(text) <= limit else text[:limit - 3].rstrip() + "..."


# one turn on the screen: user line, assistant line (wrapped), action and result
def show_turn(test_id: str, message: str, reply: str, action: str, ok: bool) -> None:
    def block(label: str, text: str) -> str:
        return textwrap.fill(text, width=100, initial_indent=f"  {label:<11}", subsequent_indent=" " * 13,
                             break_on_hyphens=False)
    print(f"\n[{'PASS' if ok else 'FAIL'}] {test_id}   action: {action}")
    print(block("User:", message.strip() or "(empty message)"))
    print(block("Assistant:", short_reply(reply, limit=400).replace(" / ", "  |  ")), flush=True)


# runs one scenario, returns its transcript, report rows and pass count
def run_scenario(sc: dict, use_llm: bool, delay: float) -> tuple[list[str], list[str], int, int]:
    injector = FailureInjector()
    cfg = Config.from_env() if use_llm else Config(llm_provider="heuristic")
    cfg.state_backend = "memory"
    cfg.use_llm_responses = False  # same wording every time, we're testing understanding not phrasing
    assistant = build_assistant(cfg, injector=injector, use_llm_factory=use_llm)

    transcript = [f"\n## {sc['id']} - {sc['title']}\n"]
    rows, passed = [], 0
    print(f"\n{'=' * 100}\n{sc['id']} - {sc['title']}\n{'=' * 100}", flush=True)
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
        rows.append(f"| {sc['id']}.{i + 1} | {message.strip()!r} | {short_reply(result.reply)} | "
                    f"{trace['action']} | {'PASS' if ok else 'FAIL'} |")
        show_turn(f"{sc['id']}.{i + 1}", message, result.reply, trace["action"], ok)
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
    sections, passed, total, scenarios_ok = [], 0, 0, 0
    for scenario in SCENARIOS:
        t, r, p, n = run_scenario(scenario, args.llm, args.delay)
        transcripts += t
        sections += [f"\n### {scenario['id']} - {scenario['title']}\n",
                     "| Test | User says | Assistant replies (shortened) | Action | Result |",
                     "|---|---|---|---|---|", *r]
        passed, total, scenarios_ok = passed + p, total + n, scenarios_ok + (p == n)

    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "transcripts.md").write_text("\n".join(transcripts))
    report = ["# Test execution report\n",
              f"{scenarios_ok}/{len(SCENARIOS)} scenarios and {passed}/{total} turns passed "
              f"(end-to-end task success rate {scenarios_ok / len(SCENARIOS):.0%}). "
              f"Run date: {now.date()}. Mode: {mode}, template replies.\n",
              "Automated suite: `pytest -v`. Each table below is one scenario from `tests/scenarios.py`; "
              "full replies are in `transcripts.md`.", *sections]
    (docs / "test_report.md").write_text("\n".join(report) + "\n")
    print(f"\n{'=' * 100}\nRESULT: {scenarios_ok}/{len(SCENARIOS)} scenarios and {passed}/{total} turns passed "
          f"(end-to-end task success rate {scenarios_ok / len(SCENARIOS):.0%})\n{'=' * 100}")
    print("Written: docs/transcripts.md, docs/test_report.md")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
