import pytest

from visa_assistant.m3_rules.failure_injection import FailureInjector
from visa_assistant.m3_rules.retriever import Retriever, tokenize
from visa_assistant.models import ServiceError


@pytest.fixture(scope="module")
def retriever():
    return Retriever()


@pytest.mark.parametrize("question,expected", [
    ("How long should my passport be valid?", "FAQ-01"),
    ("what size photos do I need", "FAQ-02"),
    ("how many months of bank statements", "FAQ-05"),
    ("how long does processing take?", "FAQ-07"),
    ("what is an invitation letter", "FAQ-09"),
    ("should I buy flight tickets before the visa", "FAQ-11"),
    ("I'm staying with my aunt, what about accommodation?", "FAQ-12"),
    ("what is ESTA", "FAQ-14"),
    ("do I need an interview", "FAQ-15"),
    ("what about my kids", "FAQ-18"),
    ("how much does the visa cost", "FAQ-19"),
    ("is IELTS accepted", "FAQ-20"),
    ("do i need a TB test", "FAQ-23"),
    ("do I need a visa for a layover", "FAQ-24"),
    ("can I work on a tourist visa", "FAQ-25"),
    ("what if my visa gets rejected", "FAQ-26"),
    ("is this real advice?", "FAQ-29"),
])
def test_questions_find_the_right_faq(retriever, question, expected):
    hit = retriever.answer(question)
    assert hit is not None and hit.faq_id == expected


@pytest.mark.parametrize("question", ["what's the weather in Paris", "tell me a joke", "who won the cricket match",
                                      "what is the capital of japan", "hello", "", "will my visa be approved"])
def test_unrelated_questions_get_no_answer(retriever, question):
    assert retriever.answer(question) is None


def test_hits_carry_a_citation(retriever):
    hit = retriever.answer("how much insurance do I need", destination="Germany")
    assert hit.faq_id == "FAQ-03"
    assert hit.citation.startswith("[FAQ-03]") and "Schengen" in hit.citation
    assert 0 < hit.score <= 1


def test_destination_context_changes_the_ranking(retriever):
    # the Schengen insurance FAQ should not win for a trip to Japan
    assert retriever.answer("how much insurance do I need", destination="Japan").faq_id == "FAQ-04"


def test_search_is_sorted_and_limited(retriever):
    hits = retriever.search("insurance", k=2)
    assert len(hits) <= 2 and hits == sorted(hits, key=lambda h: -h.score)


def test_tokenizer_handles_synonyms_and_plurals():
    assert tokenize("Photos and pics, please") == ["photo", "photo"]
    assert "fee" in tokenize("what does it cost")


def test_optional_failure_injection():
    r = Retriever(injector=FailureInjector())
    r.injector.arm("faq", "error")
    with pytest.raises(ServiceError):
        r.answer("passport validity")
    assert r.answer("passport validity").faq_id == "FAQ-01"


def test_get_entry(retriever):
    assert retriever.get("FAQ-01").question.startswith("How long")
    assert retriever.get("FAQ-99") is None
