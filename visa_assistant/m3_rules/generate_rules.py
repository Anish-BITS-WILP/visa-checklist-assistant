# Makes the fake visa rules (m3_rules/data/rules.json) from small templates.
#
#     python -m visa_assistant.m3_rules.generate_rules
#
# each rule = destination profile (documents, days, note) x purpose, tweaked for the traveller's nationality
# all of this is made up for the assignment, not real visa advice

from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent / "data" / "rules.json"

NATIONALITIES = {
    "India": "IN", "China": "CN", "Nigeria": "NG", "Brazil": "BR", "Philippines": "PH", "Pakistan": "PK",
    "Mexico": "MX", "South Africa": "ZA", "United States": "US", "United Kingdom": "UK", "Canada": "CA", "Japan": "JP",
}
DESTINATIONS = {
    "Germany": "DE", "France": "FR", "Italy": "IT", "Spain": "ES", "United Kingdom": "UK", "United States": "US",
    "Canada": "CA", "Australia": "AU", "Japan": "JP", "South Korea": "KR", "Singapore": "SG",
    "United Arab Emirates": "AE", "India": "IN",
}
SCHENGEN = {"Germany", "France", "Italy", "Spain"}
STRONG_PASSPORTS = {"United States", "United Kingdom", "Canada", "Japan"}  # these can do short stays without a visa
VISA_FREE_FOR_STRONG = SCHENGEN | {"United Kingdom", "Japan", "South Korea", "Singapore", "United Arab Emirates",
                                   "Canada", "United States"}
NO_STUDENT_RULES = {"Singapore", "United Arab Emirates"}  # gaps on purpose, so we can demo "no rule found"
BASE = ["passport", "photos", "application_form"]

# destination -> purpose -> (required extras, optional, processing days, note)
PROFILES = {
    "Schengen": {
        "tourist": (["insurance", "accommodation", "itinerary"], ["bank_statements"], 15,
                    "Appointment at the (synthetic) visa centre is mandatory; biometrics are collected on the day."),
        "business": (["insurance", "invitation_letter", "employer_letter"], ["bank_statements", "itinerary"], 15,
                     "The invitation letter must name the host company and the dates of the visit."),
        "student": (["admission_letter", "financial_proof", "insurance", "language_cert"], ["police_clearance"], 30,
                    "Proof of funds is expected for the full first year."),
    },
    "United Kingdom": {
        "tourist": (["bank_statements", "itinerary"], ["accommodation"], 21,
                    "Bank statements should show regular income and a stable balance."),
        "business": (["invitation_letter", "employer_letter", "bank_statements"], ["itinerary"], 21,
                     "The invitation letter must name the host company."),
        "student": (["admission_letter", "financial_proof", "medical_cert", "language_cert"], [], 30,
                    "Admission letter must come from a (synthetic) licensed sponsor institution."),
    },
    "United States": {
        "tourist": (["bank_statements", "employer_letter"], ["itinerary", "invitation_letter"], 60,
                    "An interview slot is needed; waiting time varies by city."),
        "business": (["invitation_letter", "employer_letter", "bank_statements"], ["itinerary"], 45,
                     "An interview slot is needed."),
        "student": (["admission_letter", "financial_proof", "language_cert"], ["police_clearance"], 45,
                    "Admission letter must come from a (synthetic) approved institution."),
    },
    "Canada": {
        "tourist": (["bank_statements", "itinerary", "employer_letter"], ["invitation_letter"], 30,
                    "Ties to the home country (job, family) are checked through the employer letter."),
        "business": (["invitation_letter", "employer_letter", "bank_statements"], ["itinerary"], 30,
                     "Biometrics are required for all applicants."),
        "student": (["admission_letter", "financial_proof", "medical_cert", "police_clearance"], ["language_cert"], 40,
                    "Proof of funds must cover tuition plus living costs for the first year."),
    },
    "Australia": {
        "tourist": (["itinerary", "bank_statements"], ["accommodation", "insurance"], 10,
                    "Usually issued as an e-visa."),
        "business": (["invitation_letter", "employer_letter"], ["bank_statements"], 15,
                     "The invitation letter must name the host company."),
        "student": (["admission_letter", "financial_proof", "insurance", "language_cert"], ["medical_cert"], 35,
                    "Overseas student health cover must be bought before applying."),
    },
    "Japan": {
        "tourist": (["itinerary", "bank_statements"], ["accommodation"], 7,
                    "A day-by-day schedule of stay is required in the itinerary."),
        "business": (["invitation_letter", "employer_letter", "itinerary"], ["bank_statements"], 7,
                     "The inviting company acts as guarantor."),
        "student": (["admission_letter", "financial_proof", "language_cert"], ["police_clearance"], 30,
                    "A certificate of eligibility from the school is expected."),
    },
    "South Korea": {
        "tourist": (["itinerary", "bank_statements", "accommodation"], [], 10,
                    "Financial proof must be in the applicant's own name."),
        "business": (["invitation_letter", "employer_letter"], ["itinerary"], 10,
                     "The invitation letter must name the host company."),
        "student": (["admission_letter", "financial_proof", "language_cert"], ["medical_cert"], 30,
                    "University admission must be confirmed in writing."),
    },
    "Singapore": {
        "tourist": (["itinerary", "accommodation", "bank_statements"], [], 5, "Usually issued as an e-visa."),
        "business": (["invitation_letter", "employer_letter"], ["itinerary"], 5,
                     "The invitation letter must name the host company."),
    },
    "United Arab Emirates": {
        "tourist": (["itinerary", "accommodation"], ["insurance"], 4, "Usually issued as an e-visa."),
        "business": (["invitation_letter", "employer_letter"], ["accommodation"], 5,
                     "A local sponsor may be requested."),
    },
    "India": {
        "tourist": (["itinerary", "accommodation", "bank_statements"], [], 7, "Usually issued as an e-visa."),
        "business": (["invitation_letter", "employer_letter", "bank_statements"], ["itinerary"], 7,
                     "The invitation letter must name the host company."),
        "student": (["admission_letter", "financial_proof", "medical_cert"], ["language_cert"], 30,
                    "Admission must come from a (synthetic) recognised institution."),
    },
}


def profile_for(destination: str) -> dict:
    return PROFILES["Schengen" if destination in SCHENGEN else destination]


def make_rule(nationality: str, destination: str, purpose: str, section: str) -> dict:
    extras, optional, days, note = profile_for(destination)[purpose]
    required = BASE + extras
    if nationality in STRONG_PASSPORTS and destination in VISA_FREE_FOR_STRONG and purpose != "student":
        # short stay with no visa, so just the border check documents
        required = ["passport", "itinerary"] + (["invitation_letter"] if purpose == "business" else ["accommodation"])
        if destination in SCHENGEN:
            required.append("insurance")
        optional, days = [], 3
        note = "Short stays need no visa in this synthetic guide; documents are for border checks."
    elif nationality == "Nigeria":
        days += 7
        note += " Original bank statements with a bank stamp are preferred."
    return {
        "rule_id": f"RULE-{NATIONALITIES[nationality]}-{DESTINATIONS[destination]}-{purpose.upper()}",
        "nationality": nationality, "destination": destination, "purpose": purpose,
        "required_docs": required, "optional_docs": optional, "processing_days": days,
        "source": f"Synthetic Visa Guide v1, s{section}", "notes": note,
    }


# every route x purpose, minus same-country routes and the gaps we left on purpose
def main() -> None:
    rules = []
    for d_index, destination in enumerate(DESTINATIONS, start=1):
        for n_index, nationality in enumerate(NATIONALITIES, start=1):
            if nationality == destination:
                continue
            for p_index, purpose in enumerate(["tourist", "business", "student"], start=1):
                if purpose == "student" and destination in NO_STUDENT_RULES:
                    continue
                rules.append(make_rule(nationality, destination, purpose, section=f"{d_index}.{n_index}.{p_index}"))
    ids = [r["rule_id"] for r in rules]
    assert len(ids) == len(set(ids)), "duplicate rule ids"
    OUT.write_text(json.dumps({"rules": rules}, indent=1))
    print(f"wrote {len(rules)} rules -> {OUT}")


if __name__ == "__main__":
    main()
