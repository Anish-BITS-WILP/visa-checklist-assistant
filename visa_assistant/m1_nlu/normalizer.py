# Cleans raw text ("USA", "Indian", "holiday") into proper values and flags the bad ones.

from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Optional

from visa_assistant.models import ExtractionResult, SlotIssue, ValidationReport

VOCAB_FILE = Path(__file__).resolve().parent / "vocabulary.json"
_ORDINALS = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2}
_STOP = {"the", "one", "a", "an", "i", "mean", "meant", "is", "it", "please", "of", "country", "to", "go",
         "going", "want", "yes", "yeah", "sorry", "um", "and", "its", "it's", "that"}


# lowercase, strip punctuation and a leading the/a/an
def _clean(s: str) -> str:
    s = s.lower().replace(".", "")
    s = re.sub(r"[^a-z0-9\s'-]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return re.sub(r"^(the|a|an)\s+", "", s)


@lru_cache(maxsize=1)
def vocab() -> dict:
    return json.loads(VOCAB_FILE.read_text())


# cleaned alias -> proper value, one table per kind
@lru_cache(maxsize=1)
def _indexes() -> dict:
    v = vocab()
    country, demonym, ambiguous, purpose, doc = {}, {}, {}, {}, {}
    for canon, spec in v["countries"].items():
        country[_clean(canon)] = canon
        country.update({_clean(a): canon for a in spec["aliases"]})
        demonym.update({_clean(d): canon for d in spec["demonyms"]})
    for key, options in v["ambiguous_countries"].items():
        ambiguous[_clean(key)] = list(options)
    for canon, aliases in v["purposes"].items():
        purpose[canon] = canon
        purpose.update({_clean(a): canon for a in aliases})
    for doc_id, spec in v["documents"].items():
        doc[_clean(doc_id.replace("_", " "))] = doc_id
        doc[_clean(spec["label"])] = doc_id
        doc.update({_clean(a): doc_id for a in spec["aliases"]})
    return dict(country=country, demonym=demonym, ambiguous=ambiguous, purpose=purpose, doc=doc)


def country_names() -> list[str]:
    return list(vocab()["countries"])


def doc_label(doc_id: str) -> str:
    return vocab()["documents"].get(doc_id, {}).get("label", doc_id)


def doc_labels() -> list[str]:
    return [d["label"] for d in vocab()["documents"].values()]


# status is "ok", "ambiguous" or "invalid"
@dataclass
class Resolution:
    status: str
    value: Optional[str] = None
    options: list[str] = field(default_factory=list)


# Closest known word for a typo. Very short words never get fuzzy matched.
def _fuzzy(key: str, keys: list[str]) -> Optional[str]:
    if len(key) < 5:
        return None
    match = difflib.get_close_matches(key, keys, n=1, cutoff=0.84)
    return match[0] if match else None


# LLM sometimes sends a phrase ("business trip"), so grab the first known word in it
def _first_mention(raw: str, kind: str):
    mentions = find_mentions(raw, kind)
    return mentions[0] if mentions else None


# alias, demonym, typo or phrase -> proper country name
def resolve_country(raw: str) -> Resolution:
    idx = _indexes()
    key = _clean(raw)
    if not key:
        return Resolution("invalid")
    if key in idx["ambiguous"]:
        return Resolution("ambiguous", options=idx["ambiguous"][key])
    if key in idx["country"]:
        return Resolution("ok", idx["country"][key])
    if key in idx["demonym"]:
        return Resolution("ok", idx["demonym"][key])
    near = _fuzzy(key, list(idx["country"]) + list(idx["ambiguous"]) + list(idx["demonym"]))
    if near:
        if near in idx["ambiguous"]:
            return Resolution("ambiguous", options=idx["ambiguous"][near])
        return Resolution("ok", idx["country"].get(near) or idx["demonym"][near])
    mention = _first_mention(raw, "country")
    if mention:
        if mention.canonical is None:
            return Resolution("ambiguous", options=mention.options)
        return Resolution("ok", mention.canonical)
    return Resolution("invalid")


def resolve_purpose(raw: str) -> Resolution:
    idx = _indexes()["purpose"]
    key = _clean(raw)
    if key in idx:
        return Resolution("ok", idx[key])
    near = _fuzzy(key, list(idx))
    if near:
        return Resolution("ok", idx[near])
    mention = _first_mention(raw, "purpose")
    return Resolution("ok", mention.canonical) if mention else Resolution("invalid")


def resolve_doc(raw: str) -> Optional[str]:
    idx = _indexes()["doc"]
    key = _clean(raw)
    if key in idx:
        return idx[key]
    near = _fuzzy(key, list(idx))
    if near:
        return idx[near]
    mention = _first_mention(raw, "doc")
    return mention.canonical if mention else None


@dataclass
class Mention:
    raw: str
    start: int
    end: int
    canonical: Optional[str] = None
    options: list[str] = field(default_factory=list)
    is_demonym: bool = False


# One regex for every known spelling of a kind (longest first), plus a lookup table
@lru_cache(maxsize=None)
def _mention_regex(kind: str):
    v = vocab()
    forms: dict[str, tuple] = {}  # spelling -> (proper value, options, is_demonym)
    if kind == "country":
        for canon, spec in v["countries"].items():
            forms[canon.lower()] = (canon, [], False)
            forms.update({a.lower(): (canon, [], False) for a in spec["aliases"]})
            forms.update({d.lower(): (canon, [], True) for d in spec["demonyms"]})
        forms.update({k.lower(): (None, opts, False) for k, opts in v["ambiguous_countries"].items()})
    elif kind == "purpose":
        for canon, aliases in v["purposes"].items():
            forms.update({a.lower(): (canon, [], False) for a in aliases + [canon]})
    elif kind == "doc":
        for doc_id, spec in v["documents"].items():
            forms.update({a.lower(): (doc_id, [], False) for a in spec["aliases"] + [spec["label"]]})
    alternatives = sorted(forms, key=len, reverse=True)
    regex = re.compile(r"(?<![\w])(" + "|".join(re.escape(a) for a in alternatives) + r")(?![\w])", re.I)
    return regex, forms


def find_mentions(text: str, kind: str) -> list[Mention]:
    regex, forms = _mention_regex(kind)
    found = []
    for m in regex.finditer(text):
        canonical, options, is_demonym = forms[m.group(1).lower()]
        found.append(Mention(m.group(1), m.start(), m.end(), canonical, list(options), is_demonym))
    return found


# "the south one", "second" etc -> the option it means, or None
def match_option(text: str, options: list[str]) -> Optional[str]:
    low = _clean(text)
    for option in options:
        if _clean(option) == low:
            return option
    tokens = [t for t in re.findall(r"[a-z0-9']+", low) if t not in _STOP]
    for t in tokens:
        if t in _ORDINALS and _ORDINALS[t] < len(options):
            return options[_ORDINALS[t]]
    hits = [o for o in options if set(tokens) & set(re.findall(r"[a-z0-9']+", o.lower()))]
    return hits[0] if len(hits) == 1 else None


def validate(ext: ExtractionResult) -> ValidationReport:
    report = ValidationReport()
    for slot in ("nationality", "destination"):
        raw = getattr(ext, slot)
        if not raw:
            continue
        res = resolve_country(raw)
        if res.status == "ok":
            setattr(report, slot, res.value)
        else:
            report.issues.append(SlotIssue(slot=slot, kind=res.status, raw=raw, options=res.options))
    if ext.purpose:
        res = resolve_purpose(ext.purpose)
        if res.status == "ok":
            report.purpose = res.value
        else:
            report.issues.append(SlotIssue(slot="purpose", kind="invalid", raw=ext.purpose))
    for raw in ext.docs_held:
        doc_id = resolve_doc(raw)
        (report.docs_held if doc_id else report.unknown_docs).append(doc_id or raw)
    for raw in ext.docs_removed:
        doc_id = resolve_doc(raw)
        (report.docs_removed if doc_id else report.unknown_docs).append(doc_id or raw)
    report.docs_held = sorted(set(report.docs_held) - set(report.docs_removed))
    report.docs_removed = sorted(set(report.docs_removed))
    return report
