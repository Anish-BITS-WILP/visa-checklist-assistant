# Test execution report

29/29 scripted turns passed. Run date: 2026-12-06. Mode: configured LLM, template replies.

Automated suite: `pytest -v`. Scenario tables below come from `tests/scenarios.py`.

| Test | User input | Expected | Actual action | Result |
|---|---|---|---|---|
| UC1.1 | "I'm an Indian citizen and I want to visit Germany for tourism" | contains `RULE-IN-DE-TOURIST`; contains `Travel / medical insurance`; contains `MISSING`; contains `Shall I save`; NOT `CHK-` | PRESENT_CHECKLIST | PASS |
| UC1.2 | 'yes' | contains `CHK-`; contains `Reference ID`; contains `saved` | SAVED | PASS |
| UC2.1 | 'Hi' | contains `Which country's passport` | GREET | PASS |
| UC2.2 | 'I want to go to Japan' | contains `Got it - destination: Japan`; contains `Which country's passport` | ASK_SLOT | PASS |
| UC2.3 | "I'm from India" | contains `Got it - nationality: India`; contains `purpose of your trip` | ASK_SLOT | PASS |
| UC2.4 | 'tourism' | contains `RULE-IN-JP-TOURIST`; contains `Flight itinerary` | PRESENT_CHECKLIST | PASS |
| UC3.1 | 'Indian going to Germany for tourism' | contains `RULE-IN-DE-TOURIST` | PRESENT_CHECKLIST | PASS |
| UC3.2 | 'I have a passport and photos' | contains `[x] Valid passport`; contains `[x] Passport-size photographs` | PRESENT_CHECKLIST | PASS |
| UC3.3 | 'Actually make it a business trip' | contains `Updated purpose: tourist -> business`; contains `RULE-IN-DE-BUSINESS`; contains `[x] Valid passport`; contains `Business invitation letter  <- MISSING`; NOT `RULE-IN-DE-TOURIST]` | PRESENT_CHECKLIST | PASS |
| UC3.4 | 'yes' | contains `CHK-`; contains `business` | SAVED | PASS |
| UC4.1 | 'I am an Indian student and I want to study in Canada' | contains `RULE-IN-CA-STUDENT` | PRESENT_CHECKLIST | PASS |
| UC4.2 | 'I have my passport, admission letter and bank statements' | contains `[x] Valid passport`; contains `[x] University admission letter`; contains `Medical examination certificate  <- MISSING` | PRESENT_CHECKLIST | PASS |
| UC4.3 | 'What are the requirements for passport photographs?' | contains `35 x 45 mm`; contains `Source: FAQ-03`; NOT `CHK-` | ANSWER_QUESTION | PASS |
| UC4.4 | 'yes' | contains `CHK-`; contains `Still to collect` | SAVED | PASS |
| UC5.1 | "I'm Indian and I want to go to Korea for tourism" | contains `South Korea or North Korea`; NOT `RULE-` | CLARIFY | PASS |
| UC5.2 | 'the south one' | contains `RULE-IN-KR-TOURIST`; contains `South Korea` | PRESENT_CHECKLIST | PASS |
| N1.1 | "I'm Brazilian and want to study in the UAE" | contains `don't have sample rules`; contains `won't guess`; NOT `RULE-BR` | NO_RULE | PASS |
| N2.1 | "I'm from Narnia" | contains `don't recognise 'Narnia'`; contains `sample rules for`; NOT `RULE-` | INVALID_VALUE | PASS |
| N3.1 | 'Will I get the visa approved?' | contains `can't predict`; contains `legal advice`; NOT `CHK-` | REFUSE | PASS |
| N4.1 | 'yes' | contains `nothing waiting for confirmation`; NOT `CHK-` | NOTHING_TO_CONFIRM | PASS |
| N5.1 | 'Indian tourist going to Japan' | contains `RULE-IN-JP-TOURIST` | PRESENT_CHECKLIST | PASS |
| N5.2 | 'yes' | contains `could NOT save`; contains `Nothing was saved`; NOT `CHK-`; NOT `Reference ID` | SAVE_FAILED | PASS |
| N5.3 | 'try again' | contains `CHK-`; contains `saved` | SAVED | PASS |
| N6.1 | 'Indian tourist going to Japan' | contains `rules service is not responding`; contains `nothing has been saved`; NOT `RULE-`; NOT `[x]` | SERVICE_ERROR | PASS |
| N6.2 | 'try again' | contains `RULE-IN-JP-TOURIST` | PRESENT_CHECKLIST | PASS |
| N7.1 | '' | contains `didn't receive a message` | FALLBACK | PASS |
| N8.1 | 'Indian tourist going to Japan' | contains `RULE-IN-JP-TOURIST` | PRESENT_CHECKLIST | PASS |
| N8.2 | 'yes, and I also have travel insurance' | contains `Noted, you have`; contains `Shall I save`; NOT `CHK-` | PRESENT_CHECKLIST | PASS |
| N8.3 | 'no' | contains `have not saved anything`; NOT `CHK-` | CONFIRM_DECLINED | PASS |
