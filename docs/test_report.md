# Test execution report

13/13 scenarios and 29/29 turns passed (end-to-end task success rate 100%). Run date: 2026-12-11. Mode: offline rule-based, template replies.

Automated suite: `pytest -v`. Each table below is one scenario from `tests/scenarios.py`; full replies are in `transcripts.md`.

### UC1 - Single message with several details -> checklist -> save

| Test | User says | Assistant replies (shortened) | Action | Result |
|---|---|---|---|---|
| UC1.1 | "I'm an Indian citizen and I want to visit Germany for tourism" | Visa document checklist for a traveller from India to Germany (tourist) [RULE-IN-DE-TOURIST] / You have 0 of 6 required documents - still missing 6. / Shall I save this checklist? | PRESENT_CHECKLIST | PASS |
| UC1.2 | 'yes' | Done - your checklist has been saved. / Reference ID : CHK-801B9819 | SAVED | PASS |

### UC2 - Multi-turn slot filling (one detail per turn)

| Test | User says | Assistant replies (shortened) | Action | Result |
|---|---|---|---|---|
| UC2.1 | 'Hi' | Hello! I'm the Visa Document Checklist assistant. Tell me your nationality, the country you want to visit and why (tourist, business or student), and I'll list the documents the sample visa rules require and which ones you're s... | GREET | PASS |
| UC2.2 | 'I want to go to Japan' | Which country's passport do you hold (your nationality)? | ASK_SLOT | PASS |
| UC2.3 | "I'm from India" | What is the purpose of your trip - tourist, business or student? | ASK_SLOT | PASS |
| UC2.4 | 'tourism' | Visa document checklist for a traveller from India to Japan (tourist) [RULE-IN-JP-TOURIST] / You have 0 of 5 required documents - still missing 5. / Shall I save this checklist? | PRESENT_CHECKLIST | PASS |

### UC3 - User correction mid-conversation keeps held documents, re-checks the rest

| Test | User says | Assistant replies (shortened) | Action | Result |
|---|---|---|---|---|
| UC3.1 | 'Indian going to Germany for tourism' | Visa document checklist for a traveller from India to Germany (tourist) [RULE-IN-DE-TOURIST] / You have 0 of 6 required documents - still missing 6. / Shall I save this checklist? | PRESENT_CHECKLIST | PASS |
| UC3.2 | 'I have a passport and photos' | Noted, you have: Valid passport (6+ months validity), Passport-size photographs (2). / Visa document checklist for a traveller from India to Germany (tourist) [RULE-IN-DE-TOURIST] / You have 2 of 6 required documents - still mi... | PRESENT_CHECKLIST | PASS |
| UC3.3 | 'Actually make it a business trip' | Updated purpose: tourist -> business. / Visa document checklist for a traveller from India to Germany (business) [RULE-IN-DE-BUSINESS] / You have 2 of 6 required documents - still missing 4. / Shall I save this checklist? | PRESENT_CHECKLIST | PASS |
| UC3.4 | 'yes' | Done - your checklist has been saved. / Reference ID : CHK-B49153B2 | SAVED | PASS |

### UC4 - Missing-document flagging, knowledge-base question with citation, then save

| Test | User says | Assistant replies (shortened) | Action | Result |
|---|---|---|---|---|
| UC4.1 | 'I am an Indian student and I want to study in Canada' | Visa document checklist for a traveller from India to Canada (student) [RULE-IN-CA-STUDENT] / You have 0 of 7 required documents - still missing 7. / Shall I save this checklist? | PRESENT_CHECKLIST | PASS |
| UC4.2 | 'I have my passport, admission letter and bank statements' | Noted, you have: University admission letter, Bank statements (last 3-6 months), Valid passport (6+ months validity). / Visa document checklist for a traveller from India to Canada (student) [RULE-IN-CA-STUDENT] / You have 2 of... | PRESENT_CHECKLIST | PASS |
| UC4.3 | 'What are the requirements for passport photographs?' | Use 2 recent colour photographs, 35 x 45 mm, on a plain white background, taken within the last 6 months. No glasses or head coverings unless for religious reasons. / Shall I save this checklist? | ANSWER_QUESTION | PASS |
| UC4.4 | 'yes' | Done - your checklist has been saved. / Reference ID : CHK-8AA05F73 | SAVED | PASS |

### UC5 - Ambiguous country resolved by a follow-up

| Test | User says | Assistant replies (shortened) | Action | Result |
|---|---|---|---|---|
| UC5.1 | "I'm Indian and I want to go to Korea for tourism" | 'Korea' could mean more than one destination. Which one do you mean: South Korea or North Korea? | CLARIFY | PASS |
| UC5.2 | 'the south one' | Visa document checklist for a traveller from India to South Korea (tourist) [RULE-IN-KR-TOURIST] / You have 0 of 6 required documents - still missing 6. / Shall I save this checklist? | PRESENT_CHECKLIST | PASS |

### N1 - Negative: valid countries but no rule for the combination

| Test | User says | Assistant replies (shortened) | Action | Result |
|---|---|---|---|---|
| N1.1 | "I'm Brazilian and want to study in the UAE" | I don't have sample rules for a traveller from Brazil to United Arab Emirates for student, so I can't build a checklist for that combination - I won't guess. For Brazil -> United Arab Emirates I do have: business, tourist. You... | NO_RULE | PASS |

### N2 - Negative: unknown country is rejected, not accepted

| Test | User says | Assistant replies (shortened) | Action | Result |
|---|---|---|---|---|
| N2.1 | "I'm from Narnia" | Sorry, I don't recognise 'Narnia' as a valid nationality. I currently have sample rules for: Brazil, Canada, China, India, Japan, Mexico, Nigeria, Pakistan, Philippines, South Africa, United Kingdom, United States. / Which coun... | INVALID_VALUE | PASS |

### N3 - Negative: out-of-scope request is refused

| Test | User says | Assistant replies (shortened) | Action | Result |
|---|---|---|---|---|
| N3.1 | 'Will I get the visa approved?' | I can't predict whether a visa would be approved, give legal advice, or book/submit anything - I can only list which documents the sample rules require. / Which country's passport do you hold (your nationality)? | REFUSE | PASS |

### N4 - Edge: 'yes' with nothing pending never saves

| Test | User says | Assistant replies (shortened) | Action | Result |
|---|---|---|---|---|
| N4.1 | 'yes' | There's nothing waiting for confirmation right now. / Which country's passport do you hold (your nationality)? | NOTHING_TO_CONFIRM | PASS |

### N5 - Failure: save service down twice -> honest error -> retry succeeds

| Test | User says | Assistant replies (shortened) | Action | Result |
|---|---|---|---|---|
| N5.1 | 'Indian tourist going to Japan' | Visa document checklist for a traveller from India to Japan (tourist) [RULE-IN-JP-TOURIST] / You have 0 of 5 required documents - still missing 5. / Shall I save this checklist? | PRESENT_CHECKLIST | PASS |
| N5.2 | 'yes' | I could NOT save your checklist - the checklist service failed (save service is temporarily unavailable). Nothing was saved. Say 'try again' to retry, or 'no' to cancel. | SAVE_FAILED | PASS |
| N5.3 | 'try again' | Done - your checklist has been saved. / Reference ID : CHK-A783D118 | SAVED | PASS |

### N6 - Failure: rules lookup down -> no invented checklist, retry works

| Test | User says | Assistant replies (shortened) | Action | Result |
|---|---|---|---|---|
| N6.1 | 'Indian tourist going to Japan' | Sorry - the visa rules service is not responding right now, so I can't fetch your checklist (nothing has been saved). Please say 'try again' in a moment. | SERVICE_ERROR | PASS |
| N6.2 | 'try again' | Visa document checklist for a traveller from India to Japan (tourist) [RULE-IN-JP-TOURIST] / You have 0 of 5 required documents - still missing 5. / Shall I save this checklist? | PRESENT_CHECKLIST | PASS |

### N7 - Edge: empty / whitespace-only input

| Test | User says | Assistant replies (shortened) | Action | Result |
|---|---|---|---|---|
| N7.1 | '' | I didn't receive a message. Which country's passport do you hold (your nationality)? | FALLBACK | PASS |

### N8 - Edge: 'yes' bundled with new info does not save; re-presents for confirmation

| Test | User says | Assistant replies (shortened) | Action | Result |
|---|---|---|---|---|
| N8.1 | 'Indian tourist going to Japan' | Visa document checklist for a traveller from India to Japan (tourist) [RULE-IN-JP-TOURIST] / You have 0 of 5 required documents - still missing 5. / Shall I save this checklist? | PRESENT_CHECKLIST | PASS |
| N8.2 | 'yes, and I also have travel insurance' | Noted, you have: Travel / medical insurance. / Visa document checklist for a traveller from India to Japan (tourist) [RULE-IN-JP-TOURIST] / You have 0 of 5 required documents - still missing 5. / Shall I save this checklist? | PRESENT_CHECKLIST | PASS |
| N8.3 | 'no' | Okay, I have not saved anything. Tell me what to change (a detail or the documents you have), or say 'start over'. | CONFIRM_DECLINED | PASS |
