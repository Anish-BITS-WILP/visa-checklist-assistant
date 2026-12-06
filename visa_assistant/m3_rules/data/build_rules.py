# Rebuilds visa_rules.json. ALL DATA IS SYNTHETIC, made up for the assignment. It is not real visa advice.
#
#   python -m visa_assistant.m3_rules.data.build_rules
#
# The JSON file is what the app reads. This script only exists so the dataset can be rebuilt and explained:
# every rule = base documents for the purpose + the destination's tweaks + the nationality's exemptions.

from __future__ import annotations

import json
from pathlib import Path

OUT_FILE = Path(__file__).resolve().parent / "visa_rules.json"
DATASET_VERSION = "synthetic-v1"

PURPOSES = ("tourist", "business", "student", "work", "medical", "transit")

NATIONALITIES = {
    "India": "IN", "Nigeria": "NG", "Pakistan": "PK", "Bangladesh": "BD", "Philippines": "PH",
    "China": "CN", "Nepal": "NP", "Brazil": "BR", "United States": "US", "United Kingdom": "GB",
}

# group decides the document tweaks, days = typical processing time in the mock world
DESTINATIONS = {
    "Germany": dict(code="DE", group="schengen", days=15),
    "France": dict(code="FR", group="schengen", days=15),
    "Italy": dict(code="IT", group="schengen", days=15),
    "Spain": dict(code="ES", group="schengen", days=15),
    "United Kingdom": dict(code="GB", group="uk", days=21),
    "United States": dict(code="US", group="us", days=45),
    "Canada": dict(code="CA", group="canada", days=30),
    "Australia": dict(code="AU", group="australia", days=20),
    "Japan": dict(code="JP", group="asia", days=5),
    "Singapore": dict(code="SG", group="asia", days=3),
    "United Arab Emirates": dict(code="AE", group="asia", days=4),
    "South Korea": dict(code="KR", group="asia", days=10),
}

# Who can visit short-term (tourist / business / transit / short medical) without a visa, in the mock world.
# Value = name of the online travel authorisation they still need, or "" if none.
VISA_FREE = {
    "United States": {d: "" for d in DESTINATIONS} | {"United Kingdom": "UK ETA", "Australia": "Australian ETA",
                                                       "South Korea": "K-ETA"},
    "United Kingdom": {d: "" for d in DESTINATIONS} | {"United States": "ESTA", "Canada": "eTA",
                                                        "Australia": "Australian ETA", "South Korea": "K-ETA"},
    "Brazil": {"Germany": "", "France": "", "Italy": "", "Spain": "", "United Kingdom": "UK ETA", "Japan": "",
               "Singapore": "", "United Arab Emirates": "", "South Korea": "K-ETA"},
    "China": {"Singapore": "", "United Arab Emirates": ""},
    "Philippines": {"Singapore": "", "Japan": ""},
}

# Mock airside-transit visa lists, and the mock TB-test list for long UK/Canada/Australia stays.
TRANSIT_VISA = {
    "schengen": {"Nigeria", "Pakistan", "Bangladesh", "Nepal"},
    "uk": {"India", "Nigeria", "Pakistan", "Bangladesh", "Nepal", "China"},
    "us": set(NATIONALITIES) - {"United Kingdom"},   # everyone else needs a transit visa
    "canada": set(NATIONALITIES) - {"United States", "United Kingdom", "Brazil"},
}
TB_TEST = {"India", "Nigeria", "Pakistan", "Bangladesh", "Philippines", "China", "Nepal"}

# base documents when a visa IS needed: (required, optional)
BASE = {
    "tourist": (["passport", "photos", "application_form", "itinerary", "accommodation", "bank_statements"],
                ["insurance", "employer_letter", "invitation_letter"]),
    "business": (["passport", "photos", "application_form", "invitation_letter", "employer_letter", "bank_statements"],
                 ["itinerary", "accommodation", "insurance"]),
    "student": (["passport", "photos", "application_form", "admission_letter", "financial_proof"],
                ["language_cert", "accommodation", "insurance", "medical_cert", "police_clearance"]),
    "work": (["passport", "photos", "application_form", "employer_letter", "police_clearance"],
             ["language_cert", "medical_cert", "financial_proof"]),
    "medical": (["passport", "photos", "application_form", "medical_cert", "financial_proof"],
                ["accommodation", "itinerary", "insurance", "invitation_letter"]),
    "transit": (["passport", "photos", "application_form", "itinerary"], ["bank_statements"]),
}

VISA_NAMES = {
    "schengen": {"tourist": "Schengen short-stay (C) visa", "business": "Schengen short-stay (C) business visa",
                 "student": "national long-stay (D) student visa", "work": "national long-stay (D) work visa",
                 "medical": "Schengen short-stay (C) medical visa", "transit": "Schengen airport transit (A) visa"},
    "uk": {"tourist": "Standard Visitor visa", "business": "Standard Visitor visa (business)",
           "student": "Student visa", "work": "Skilled Worker visa", "medical": "Standard Visitor visa (medical)",
           "transit": "Direct Airside Transit visa"},
    "us": {"tourist": "B-2 visitor visa", "business": "B-1 business visa", "student": "F-1 student visa",
           "work": "H-1B work visa", "medical": "B-2 visitor visa (medical)", "transit": "C-1 transit visa"},
    "canada": {"tourist": "Visitor visa (TRV)", "business": "Visitor visa (business)", "student": "Study permit",
               "work": "Work permit", "medical": "Visitor visa (medical)", "transit": "Transit visa"},
    "australia": {"tourist": "Visitor visa (subclass 600)", "business": "Visitor visa (business stream)",
                  "student": "Student visa (subclass 500)", "work": "Skills in Demand visa",
                  "medical": "Medical Treatment visa (subclass 602)", "transit": "Transit visa (subclass 771)"},
    "asia": {"tourist": "tourist visa", "business": "business visa", "student": "student visa",
             "work": "employment visa", "medical": "medical visa", "transit": "transit visa"},
}


def _add(lst: list[str], *docs: str) -> None:
    for d in docs:
        if d not in lst:
            lst.append(d)


def _drop(lst: list[str], *docs: str) -> None:
    for d in docs:
        if d in lst:
            lst.remove(d)


# documents and notes for a route where a visa is needed
def _visa_route(nat: str, dest: str, purpose: str) -> tuple[list[str], list[str], str, int]:
    spec = DESTINATIONS[dest]
    group = spec["group"]
    req, opt = (list(x) for x in BASE[purpose])
    name = VISA_NAMES[group][purpose]
    notes = [f"{dest} {name} required." if group == "asia" else f"{name} required."]
    days = spec["days"]

    if group == "schengen":
        if purpose in ("tourist", "business", "medical", "transit"):
            _add(req, "insurance")  # mock rule: cover of at least EUR 30,000
            notes.append("Travel insurance with at least EUR 30,000 medical cover is mandatory.")
        if purpose == "student":
            _add(req, "insurance")
            notes.append("Proof of funds for the first year must be shown (blocked account or scholarship letter).")
        if purpose == "work":
            _add(req, "language_cert")
        if purpose in ("student", "work"):
            days = 45
    elif group == "uk":
        _drop(req, "insurance")
        if purpose == "student":
            _add(req, "language_cert")
            notes.append("The admission letter must be the university's Confirmation of Acceptance (CAS).")
        if purpose == "work":
            _add(req, "language_cert")
            notes.append("The employer letter must include a Certificate of Sponsorship number.")
        if purpose in ("student", "work") and nat in TB_TEST:
            _add(req, "medical_cert")
            notes.append("A TB test certificate from an approved clinic is required for stays over 6 months.")
    elif group == "us":
        _drop(req, "itinerary", "accommodation")
        _add(opt, "itinerary", "accommodation")
        notes.append("An in-person interview at the consulate is required. The application form is the online DS-160.")
        if purpose == "student":
            notes.append("The admission letter must be the school's Form I-20.")
        if purpose == "work":
            notes.append("The employer letter must reference an approved petition.")
    elif group == "canada":
        notes.append("Biometrics (fingerprints and photo) must be given at a visa application centre.")
        if purpose in ("student", "work") and nat in TB_TEST:
            _add(req, "medical_cert")
            notes.append("An immigration medical exam is required.")
        if purpose == "student":
            _add(req, "language_cert")
    elif group == "australia":
        _drop(req, "photos")
        _add(opt, "photos")
        notes.append("Applied for online; no passport submission.")
        if purpose == "student":
            _add(req, "insurance", "language_cert")
            notes.append("Overseas Student Health Cover (OSHC) is required for the whole stay.")
        if purpose == "work":
            _add(req, "language_cert", "medical_cert")
        if purpose == "medical":
            notes.append("A letter from the treating hospital with cost estimates is required.")
    elif group == "asia":
        if purpose in ("student", "work"):
            notes.append("The sponsor (school or employer) usually files a certificate of eligibility first.")
            days += 15
        if dest == "United Arab Emirates" and purpose in ("tourist", "business"):
            _drop(req, "application_form")
            notes.append("Applied for online through an airline, hotel or sponsor.")

    _drop(opt, *req)
    return req, opt, " ".join(notes), days


# documents and notes for a visa-free short visit
def _visa_free_route(nat: str, dest: str, purpose: str, eta: str) -> tuple[list[str], list[str], str, int]:
    req = ["passport"]
    opt: list[str] = []
    stay = "30 days" if dest in ("Singapore", "United Arab Emirates") and nat in ("China", "Philippines") else "90 days"
    if purpose == "tourist":
        opt = ["itinerary", "accommodation", "bank_statements", "insurance"]
        note = f"No visa needed for tourism stays up to {stay}."
    elif purpose == "business":
        opt = ["invitation_letter", "employer_letter", "itinerary"]
        note = f"No visa needed for business meetings and conferences up to {stay} (no paid work)."
    elif purpose == "medical":
        req += ["medical_cert", "financial_proof"]
        opt = ["accommodation", "insurance"]
        note = f"Treatment visits up to {stay} are allowed without a visa; carry the hospital letter and proof of funds."
    else:  # transit
        req += ["itinerary"]
        note = "No visa needed to transit; an onward ticket must be shown."
    if eta:
        req.insert(1, "application_form")
        note += f" An online {eta} must be approved before travel (the application form above)."
    return req, opt, note, (3 if eta else 0)


def build() -> list[dict]:
    rules = []
    for nat, nat_code in NATIONALITIES.items():
        for dest, spec in DESTINATIONS.items():
            if nat == dest:
                continue  # citizens don't need a visa for their own country
            for purpose in PURPOSES:
                free = VISA_FREE.get(nat, {})
                if purpose == "transit":
                    # transit is visa-free unless the destination's list names this nationality
                    visa_free = nat not in TRANSIT_VISA.get(spec["group"], set())
                else:
                    visa_free = purpose in ("tourist", "business", "medical") and dest in free
                if visa_free:
                    req, opt, notes, days = _visa_free_route(nat, dest, purpose, free.get(dest, ""))
                else:
                    req, opt, notes, days = _visa_route(nat, dest, purpose)
                rules.append(dict(
                    rule_id=f"R-{nat_code}-{spec['code']}-{purpose[:3].upper()}",
                    nationality=nat, destination=dest, purpose=purpose,
                    required_docs=req, optional_docs=opt,
                    notes=notes + " (Synthetic data, not real visa advice.)",
                    processing_days=days,
                    source=f"Synthetic Visa Rules Dataset {DATASET_VERSION}, {dest} / {purpose}",
                ))
    return rules


def main() -> None:
    rules = build()
    lines = ",\n".join("    " + json.dumps(r, ensure_ascii=False) for r in rules)
    OUT_FILE.write_text(
        '{\n  "version": "%s",\n  "disclaimer": "Synthetic data for a university assignment. Not real visa advice.",\n'
        '  "rules": [\n%s\n  ]\n}\n' % (DATASET_VERSION, lines))
    print(f"wrote {len(rules)} rules to {OUT_FILE}")


if __name__ == "__main__":
    main()
