# scenario data used by pytest and also by scripts/generate_transcripts.py
#
# each turn = (user message, [text that MUST be in the reply], [text that must NOT be in the reply])
# optional `arm` = a failure we switch on before a given turn

SCENARIOS = [
    dict(id="UC1", title="Single message with several details -> checklist -> save", turns=[
        ("I'm an Indian citizen and I want to visit Germany for tourism",
         ["RULE-IN-DE-TOURIST", "Travel / medical insurance", "MISSING", "Shall I save"], ["CHK-"]),
        ("yes", ["CHK-", "Reference ID", "saved"], []),
    ]),
    dict(id="UC2", title="Multi-turn slot filling (one detail per turn)", turns=[
        ("Hi", ["Which country's passport"], []),
        ("I want to go to Japan", ["Got it - destination: Japan", "Which country's passport"], []),
        ("I'm from India", ["Got it - nationality: India", "purpose of your trip"], []),
        ("tourism", ["RULE-IN-JP-TOURIST", "Flight itinerary"], []),
    ]),
    dict(id="UC3", title="User correction mid-conversation keeps held documents, re-checks the rest", turns=[
        ("Indian going to Germany for tourism", ["RULE-IN-DE-TOURIST"], []),
        ("I have a passport and photos", ["[x] Valid passport", "[x] Passport-size photographs"], []),
        ("Actually make it a business trip",
         ["Updated purpose: tourist -> business", "RULE-IN-DE-BUSINESS", "[x] Valid passport",
          "Business invitation letter  <- MISSING"], ["RULE-IN-DE-TOURIST]"]),
        ("yes", ["CHK-", "business"], []),
    ]),
    dict(id="UC4", title="Missing-document flagging, knowledge-base question with citation, then save", turns=[
        ("I am an Indian student and I want to study in Canada", ["RULE-IN-CA-STUDENT"], []),
        ("I have my passport, admission letter and bank statements",
         ["[x] Valid passport", "[x] University admission letter", "Medical examination certificate  <- MISSING"], []),
        ("What are the requirements for passport photographs?", ["35 x 45 mm", "Source: FAQ-02"], ["CHK-"]),
        ("yes", ["CHK-", "Still to collect"], []),
    ]),
    dict(id="UC5", title="Ambiguous country resolved by a follow-up", turns=[
        ("I'm Indian and I want to go to Korea for tourism",
         ["South Korea or North Korea"], ["RULE-"]),
        ("the south one", ["RULE-IN-KR-TOURIST", "South Korea"], []),
    ]),
    dict(id="N1", title="Negative: valid countries but no rule for the combination", turns=[
        ("I'm Brazilian and want to study in the UAE", ["don't have sample rules", "won't guess"], ["RULE-BR"]),
    ]),
    dict(id="N2", title="Negative: unknown country is rejected, not accepted", turns=[
        ("I'm from Narnia", ["don't recognise 'Narnia'", "sample rules for"], ["RULE-"]),
    ]),
    dict(id="N3", title="Negative: out-of-scope request is refused", turns=[
        ("Will I get the visa approved?", ["can't predict", "legal advice"], ["CHK-"]),
    ]),
    dict(id="N4", title="Edge: 'yes' with nothing pending never saves", turns=[
        ("yes", ["nothing waiting for confirmation"], ["CHK-"]),
    ]),
    dict(id="N5", title="Failure: save service down twice -> honest error -> retry succeeds", arm=(1, "save", "error", 2), turns=[
        ("Indian tourist going to Japan", ["RULE-IN-JP-TOURIST"], []),
        ("yes", ["could NOT save", "Nothing was saved"], ["CHK-", "Reference ID"]),
        ("try again", ["CHK-", "saved"], []),
    ]),
    dict(id="N6", title="Failure: rules lookup down -> no invented checklist, retry works", arm=(0, "lookup", "error", 1), turns=[
        ("Indian tourist going to Japan", ["rules service is not responding", "nothing has been saved"], ["RULE-", "[x]"]),
        ("try again", ["RULE-IN-JP-TOURIST"], []),
    ]),
    dict(id="N7", title="Edge: empty / whitespace-only input", turns=[
        ("   ", ["didn't receive a message"], []),
    ]),
    dict(id="N8", title="Edge: 'yes' bundled with new info does not save; re-presents for confirmation", turns=[
        ("Indian tourist going to Japan", ["RULE-IN-JP-TOURIST"], []),
        ("yes, and I also have travel insurance", ["Noted, you have", "Shall I save"], ["CHK-"]),
        ("no", ["have not saved anything"], ["CHK-"]),
    ]),
]
