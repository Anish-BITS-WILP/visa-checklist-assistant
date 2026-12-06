# FAQ search. Plain TF-IDF over our own FAQ file (no embeddings, no vector DB: out of scope for Phase I).
# Every answer comes back with its FAQ id and source so the reply can cite it. Below the score
# threshold we return nothing, and the assistant says it doesn't know (NO_ANSWER) instead of guessing.

from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

from visa_assistant.m3_rules.failure_injection import FailureInjector

FAQ_FILE = Path(__file__).resolve().parent / "data" / "faq.json"
MIN_SCORE = 0.2  # tuned on tests/m3_rules/test_retriever.py

_STOP = set("""a an the and or but if of to in on at for from by with about as is are was were be been being am
do does did doing have has had having i me my mine we our you your he she it its they them their this that these
those what which who whom when where why how can could should would will shall may might must need needs needed
there here than then so too very just also any some much many more most please tell know want get got go going
im i'm ive i've dont don't wanna like visa""".split())

# user words -> the word our FAQ uses
_SYNONYMS = {
    "pic": "photo", "picture": "photo", "image": "photo", "selfie": "photo",
    "cost": "fee", "price": "fee", "charge": "fee", "expensive": "fee",
    "insured": "insurance", "cover": "insurance",
    "kid": "child", "children": "child", "minor": "child", "baby": "child",
    "reject": "refuse", "rejected": "refuse", "rejection": "refuse", "denied": "refuse", "refused": "refuse",
    "stopover": "transit", "layover": "transit", "connecting": "transit",
    "expire": "validity", "expiry": "validity", "expires": "validity", "valid": "validity",
    "translate": "translation", "xerox": "copy", "photocopy": "copy",
}


def _stem(word: str) -> str:
    if len(word) > 5 and word.endswith("ing"):
        return word[:-3]
    if len(word) > 4 and word.endswith("ed"):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def tokenize(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in _STOP or (len(w) < 2 and not w.isdigit()):
            continue
        w = _SYNONYMS.get(w, w)
        out.append(_SYNONYMS.get(_stem(w), _stem(w)))
    return out


class FaqEntry(BaseModel):
    id: str
    question: str
    answer: str
    tags: list[str] = Field(default_factory=list)
    source: str = ""
    destinations: list[str] = Field(default_factory=list)  # empty = applies everywhere
    purposes: list[str] = Field(default_factory=list)


class FaqHit(BaseModel):
    faq_id: str
    question: str
    answer: str
    source: str
    score: float
    citation: str  # e.g. "[FAQ-03] Synthetic FAQ synthetic-v1, Schengen / Insurance"


class Retriever:
    def __init__(self, faq_file: Optional[Path] = None, min_score: float = MIN_SCORE,
                 injector: Optional[FailureInjector] = None):
        self.faq_file = Path(faq_file) if faq_file else FAQ_FILE
        self.min_score = min_score
        self.injector = injector  # optional: only checks "faq" if given
        raw = json.loads(self.faq_file.read_text(encoding="utf-8"))
        self.entries = [FaqEntry.model_validate(e) for e in raw["faqs"]]
        if len({e.id for e in self.entries}) != len(self.entries):
            raise ValueError("duplicate FAQ ids")
        self._build_index()

    # question and tags count double: they say what the entry is about, the answer adds detail
    def _entry_tokens(self, e: FaqEntry) -> list[str]:
        return tokenize(e.question) * 2 + tokenize(" ".join(e.tags)) * 2 + tokenize(e.answer)

    def _build_index(self) -> None:
        docs = [Counter(self._entry_tokens(e)) for e in self.entries]
        n = len(docs)
        df = Counter(t for d in docs for t in d)
        self._idf = {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items()}
        self._vectors = [self._vector(d) for d in docs]

    def _vector(self, counts: Counter) -> dict[str, float]:
        vec = {t: (1 + math.log(c)) * self._idf[t] for t, c in counts.items() if t in self._idf}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {t: v / norm for t, v in vec.items()}

    # Scope boost: an entry about Schengen is worth less when the user is going to Japan.
    @staticmethod
    def _context_weight(e: FaqEntry, destination: Optional[str], purpose: Optional[str]) -> float:
        w = 1.0
        if e.destinations and destination:
            w *= 1.15 if destination in e.destinations else 0.5
        if e.purposes and purpose:
            w *= 1.15 if purpose in e.purposes else 0.6
        return w

    # Best matches first; only those at or above min_score.
    def search(self, question: str, destination: Optional[str] = None, purpose: Optional[str] = None,
               k: int = 3) -> list[FaqHit]:
        if self.injector is not None:
            self.injector.check("faq")
        q = self._vector(Counter(tokenize(question or "")))
        if not q:
            return []
        hits = []
        for e, vec in zip(self.entries, self._vectors):
            score = sum(w * vec.get(t, 0.0) for t, w in q.items()) * self._context_weight(e, destination, purpose)
            score = min(score, 1.0)
            if score >= self.min_score:
                hits.append(FaqHit(faq_id=e.id, question=e.question, answer=e.answer, source=e.source,
                                   score=round(score, 4), citation=f"[{e.id}] {e.source}"))
        hits.sort(key=lambda h: (-h.score, h.faq_id))
        return hits[:k]

    # The single best answer, or None (-> NO_ANSWER).
    def answer(self, question: str, destination: Optional[str] = None,
               purpose: Optional[str] = None) -> Optional[FaqHit]:
        hits = self.search(question, destination, purpose, k=1)
        return hits[0] if hits else None

    def get(self, faq_id: str) -> Optional[FaqEntry]:
        return next((e for e in self.entries if e.id == faq_id), None)
