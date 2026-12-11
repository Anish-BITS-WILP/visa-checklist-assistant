# Draws the D2 diagrams into docs/diagrams/ (png, 200 dpi)
#
# python scripts/make_diagrams.py

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "docs" / "diagrams"
COLORS = {  # module -> (fill, edge)
    "M1": ("#dbeafe", "#2563eb"), "M2": ("#dcfce7", "#16a34a"), "M3": ("#ffedd5", "#ea580c"),
    "M4": ("#f3e8ff", "#9333ea"), "EXT": ("#f3f4f6", "#6b7280"), "DATA": ("#fef9c3", "#ca8a04"),
}


def canvas(width: float, height: float, title: str):
    fig, ax = plt.subplots(figsize=(width, height))
    ax.set_xlim(0, width)
    ax.set_ylim(0, height)
    ax.axis("off")
    ax.set_title(title, fontsize=15, fontweight="bold", pad=12)
    return fig, ax


# box with centred text; returns its position so arrows can use it
def box(ax, x, y, w, h, text, kind="M2", size=9, bold=False, dashed=False, container=False):
    fill, edge = COLORS[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                fc="none" if container else fill, ec=edge, lw=1.6,
                                ls="--" if dashed else "-", zorder=1 if container else 2))
    if text:
        if container:
            ax.text(x + w / 2, y + h - 0.2, text, ha="center", va="top", fontsize=size + 1,
                    fontweight="bold", color=edge, zorder=3)
        else:
            ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size,
                    fontweight="bold" if bold else "normal", zorder=3)
    return (x, y, w, h)


def arrow(ax, p1, p2, label="", both=False, dashed=False, color="#374151", rad=0.0, lx=0.0, ly=0.12, size=8):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="<|-|>" if both else "-|>", mutation_scale=13, lw=1.4,
                                 color=color, ls="--" if dashed else "-", connectionstyle=f"arc3,rad={rad}",
                                 zorder=4))
    if label:
        ax.text((p1[0] + p2[0]) / 2 + lx, (p1[1] + p2[1]) / 2 + ly, label, ha="center", fontsize=size,
                color=color, zorder=5, bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.9))


def legend(ax, x, y):
    items = [("M1", "Module 1 - NLU"), ("M2", "Module 2 - Dialogue manager"), ("M3", "Module 3 - Knowledge & tools"),
             ("M4", "Module 4 - Interface & responses"), ("DATA", "Data files"), ("EXT", "External / optional")]
    ax.legend(handles=[Patch(fc=COLORS[k][0], ec=COLORS[k][1], label=t) for k, t in items], loc="lower left",
              bbox_to_anchor=(x, y), fontsize=8, frameon=True, ncol=3)


# Figure 1: the big picture
def fig_architecture() -> None:
    fig, ax = canvas(16, 10.6, "Figure 1 - High-level component architecture")
    box(ax, 0.3, 9.0, 1.9, 0.9, "User", "EXT", 10, True)
    box(ax, 3.2, 8.8, 5.6, 1.2, "Interface  [M4]\nCLI  |  Streamlit UI  |  FastAPI (POST /chat)", "M4", 10, True)
    arrow(ax, (2.2, 9.45), (3.2, 9.45), "message", both=True)

    box(ax, 3.2, 3.6, 5.6, 4.7, "Dialogue Manager  [M2]   DialogueManager.handle()", "M2", container=True)
    box(ax, 3.45, 6.55, 2.45, 1.0, "1  Load state\n(state_store.py)", "M2")
    box(ax, 6.1, 6.55, 2.45, 1.0, "7  Save state\n+ debug trace", "M2")
    box(ax, 3.45, 5.05, 2.45, 1.2, "4  Apply updates\n+ invalidate stale data\n(corrections.py)", "M2")
    box(ax, 6.1, 5.05, 2.45, 1.2, "5  Policy  _decide()\nchoose one Action\n(ask / clarify / save ...)", "M2")
    box(ax, 3.45, 3.85, 5.1, 0.95, "SessionState  (slots, documents held, step,\npending_confirmation, pending_clarification)",
        "DATA", 8.5)
    arrow(ax, (5.5, 8.8), (5.5, 8.3), "", both=True)
    arrow(ax, (7.2, 8.8), (7.2, 8.3), "", both=True)
    ax.text(5.4, 8.5, "msg", fontsize=7, ha="right")
    ax.text(7.25, 8.5, "reply", fontsize=7, ha="left")

    # NLU
    box(ax, 0.3, 3.6, 2.5, 4.7, "NLU  [M1]", "M1", container=True)
    box(ax, 0.45, 5.6, 2.2, 1.9, "2  Extractor\nLLM forced tool-call\n-> JSON (validated)\nfallback: rule-based", "M1", 8.5)
    box(ax, 0.45, 3.8, 2.2, 1.55, "3  Normalizer /\nValidator\naliases, typos,\nambiguity", "M1", 8.5)
    arrow(ax, (3.2, 6.6), (2.8, 6.6), "text", both=True, ly=0.15)
    arrow(ax, (3.2, 4.5), (2.8, 4.5), "values", both=True, ly=0.15)

    box(ax, 9.4, 3.6, 3.2, 4.7, "Tools & Knowledge  [M3]", "M3", container=True)
    box(ax, 9.55, 6.55, 2.9, 1.1, "6a  Rules lookup\n+ document diff", "M3", 8.5)
    box(ax, 9.55, 5.2, 2.9, 1.1, "6b  FAQ retriever\n(TF-IDF + source id)", "M3", 8.5)
    box(ax, 9.55, 3.85, 2.9, 1.1, "6c  Save checklist\n(idempotent, 1 retry)", "M3", 8.5)
    arrow(ax, (8.8, 5.65), (9.4, 5.65), "act", both=True, ly=0.15)
    box(ax, 13.1, 6.1, 2.6, 1.7, "rules.json (429 rules)\nvocabulary.json\nfaq.md", "DATA", 8.5)
    box(ax, 13.1, 3.85, 2.6, 1.1, "saved_checklists.json", "DATA", 8.5)
    arrow(ax, (12.45, 7.1), (13.1, 7.1), both=True)
    arrow(ax, (12.45, 5.75), (13.1, 6.4), both=True)
    arrow(ax, (12.45, 4.4), (13.1, 4.4), both=True)
    box(ax, 13.1, 5.15, 2.6, 0.7, "Failure injector\n(demo/tests)", "EXT", 8)
    arrow(ax, (14.4, 5.15), (14.4, 4.95), "", dashed=True)

    # responder, state store, LLM
    box(ax, 3.2, 1.35, 5.6, 1.35, "8  Response generation  [M4]  (responder.py)\nTemplates for all facts  +  optional LLM rephrase\nof simple questions, accepted only if grounded()",
        "M4", 8.5)
    arrow(ax, (6.0, 3.6), (6.0, 2.7), "Action", both=False, lx=0.45)
    arrow(ax, (3.2, 2.0), (2.6, 2.0), "", dashed=True)
    box(ax, 9.4, 1.35, 3.2, 1.35, "State store  [M2]\nJSON file per session\n(or in-memory for tests)", "M2", 8.5)
    arrow(ax, (9.4, 2.0), (8.8, 3.9), "load / save", both=True, rad=-0.1, lx=0.5)
    box(ax, 0.3, 1.35, 2.3, 1.35, "Gemini LLM\n(free tier)", "EXT", 8.5, dashed=True)
    arrow(ax, (1.45, 2.7), (1.45, 3.6), "understand", both=True, dashed=True, lx=0.6)
    ax.text(2.9, 2.15, "rephrase", fontsize=7.5, ha="center", color="#374151")
    legend(ax, 0.2, -0.02)
    ax.text(15.7, 0.2, "Numbers are component ids; the full step order is in Figure 2", ha="right", fontsize=8, style="italic")
    fig.savefig(OUT / "fig1_architecture.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


# Figure 2: one message, step by step
def fig_pipeline() -> None:
    fig, ax = canvas(16, 7.6, "Figure 2 - User-to-response pipeline (one turn)")
    steps = [
        ("1  Receive", "m4_response/ (CLI, UI,\nAPI)\ntrim to 1000 chars\nempty -> fallback reply", "M4"),
        ("2  Load state", "state_store.py\nSessionState by\nsession id", "M2"),
        ("3  Extract", "extractor.py\nLLM tool-call -> JSON\nretry once, else\nrule-based fallback", "M1"),
        ("4  Guards", "manager.py\nonly an explicit\n'start over' can reset\nthe session", "M2"),
        ("5  Normalize\n& validate", "normalizer.py\n'USA' -> United States\nflags invalid /\nambiguous values", "M1"),
        ("6  Apply updates", "corrections.py\nset / correct slots\nkeep documents,\ndrop stale rule + yes", "M2"),
        ("7  Decide", "manager._decide()\nask, clarify, answer,\nlook up, present,\nsave or refuse", "M2"),
        ("8  Act", "m3_rules/\nrules lookup, doc diff,\nFAQ search, save\n(1 retry)", "M3"),
        ("9  Render", "responder.py\ntemplate text; LLM may\nrephrase questions\nonly if grounded()", "M4"),
        ("10  Save + reply", "store.save()\ntrace: intent, action,\nlatency\nreply to the user", "M2"),
    ]
    w, h = 2.7, 2.3
    pos = []
    for i, (title, body, kind) in enumerate(steps):
        row, col = divmod(i, 5)
        x = 0.4 + col * 3.1
        y = 4.3 if row == 0 else 0.9
        box(ax, x, y, w, h, "", kind)
        ax.text(x + w / 2, y + h - 0.3, title, ha="center", va="top", fontsize=10, fontweight="bold", zorder=5)
        ax.text(x + w / 2, y + 0.85, body, ha="center", va="center", fontsize=8, zorder=5)
        pos.append((x, y))
    for i in range(9):
        (x1, y1), (x2, y2) = pos[i], pos[i + 1]
        if i == 4:  # wrap to the next row
            arrow(ax, (x1 + w / 2, y1), (x2 + w / 2, y2 + h), rad=0.0)
        else:
            arrow(ax, (x1 + w, y1 + h / 2), (x2, y2 + h / 2))
    ax.text(0.4, 0.35, "Input preprocessing: steps 1, 4, 5   |   Intent/model handling: step 3   |   Application logic: steps 6-8   |   "
            "State persistence: steps 2, 10   |   Response generation: step 9", fontsize=8.5, style="italic")
    legend(ax, 0.3, -0.12)
    fig.savefig(OUT / "fig2_pipeline.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


# Figure 3: states, and what we keep in state
def fig_state_machine() -> None:
    fig, ax = canvas(16, 9.4, "Figure 3 - Dialogue state machine and context design")
    states = {"collect": (2.2, 6.8), "confirm": (7.2, 6.8), "done": (12.2, 6.8), "review": (7.2, 3.9)}
    notes = {"collect": "gathering slots /\nneeds (re)lookup", "confirm": "checklist shown,\nwaiting for yes / no",
             "done": "checklist saved,\nreference ID issued", "review": "user said no,\nnothing saved"}
    for name, (x, y) in states.items():
        box(ax, x - 1.3, y - 0.7, 2.6, 1.4, "", "M2")
        ax.text(x, y + 0.2, name.upper(), ha="center", fontsize=11, fontweight="bold", zorder=5)
        ax.text(x, y - 0.25, notes[name], ha="center", fontsize=8, zorder=5)
    arrow(ax, (3.5, 7.1), (5.9, 7.1), "3 slots valid + rule found\n-> present checklist", ly=0.2)
    arrow(ax, (8.5, 7.1), (10.9, 7.1), "'yes' and nothing else changed\n-> save succeeds", ly=0.2)
    arrow(ax, (5.9, 6.5), (3.5, 6.5), "slot or document changed\n-> drop rule + old 'yes',\nre-lookup, re-diff docs",
          ly=-0.6, color="#b45309")
    arrow(ax, (7.2, 6.1), (7.2, 4.6), "'no'", lx=0.35, ly=0.0)
    arrow(ax, (5.9, 4.1), (2.6, 6.1), "any change or\nnew detail", ly=0.0, lx=-0.5, color="#b45309")
    arrow(ax, (12.2, 7.5), (2.2, 7.5), "any change after saving -> new checklist (new reference ID)", rad=0.16,
          ly=0.95, color="#b45309")
    ax.text(12.2, 4.2, "save fails -> stays in CONFIRM\n(confirmation kept); 'try again' retries", ha="center",
            fontsize=8.5, color="#b91c1c")
    ax.text(12.2, 3.3, "'start over' (explicit request only)\n-> fresh session", ha="center", fontsize=8.5, color="#374151")

    box(ax, 0.4, 0.3, 7.4, 1.9, "", "DATA")
    ax.text(0.6, 2.05, "SessionState (kept outside the LLM, saved after every turn)", fontsize=9.5, fontweight="bold",
            va="top", zorder=5)
    ax.text(0.6, 1.65, "nationality | destination | purpose        docs_held (document ids)        rule (retrieved Rule)\n"
            "step: collect / confirm / review / done      awaiting_slot (what we just asked)\n"
            "pending_confirmation (waiting for yes/no)    pending_clarification {slot, options}\n"
            "saved_checklist_id | last_saved_id           history (last 40 messages)", fontsize=8, va="top", zorder=5)
    box(ax, 8.2, 0.3, 7.4, 1.9, "", "M2")
    ax.text(8.4, 2.05, "Policy priority in _decide()  (first match wins)", fontsize=9.5, fontweight="bold", va="top", zorder=5)
    ax.text(8.4, 1.65, "1  invalid / ambiguous value -> ask about exactly that\n2  out of scope -> refuse politely\n"
            "3  question -> answer from FAQ with source      4  yes / no (only if nothing else changed)\n"
            "5  missing slot -> ask   |   all filled -> look up rule -> present checklist", fontsize=8, va="top", zorder=5)
    fig.savefig(OUT / "fig3_state_machine.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig_architecture()
    fig_pipeline()
    fig_state_machine()
    print("wrote", *sorted(p.name for p in OUT.glob("*.png")))


if __name__ == "__main__":
    main()
