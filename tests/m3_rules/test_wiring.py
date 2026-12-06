# Builds Module 3 exactly the way visa_assistant/factory.py does, so a signature change breaks here first.

from visa_assistant.config import Config
from visa_assistant.m3_rules import ChecklistService, FailureInjector, Retriever, RulesService


def test_factory_style_construction(tmp_path):
    cfg = Config(data_dir=tmp_path, fail_lookup="error:1", fail_save="")
    injector = FailureInjector.from_config(cfg.fail_lookup, cfg.fail_save)
    rules = RulesService(injector=injector)
    checklists = ChecklistService(cfg.data_dir / "saved_checklists.json", injector)
    retriever = Retriever()

    # one full happy path through the tools, with the configured lookup failure first
    try:
        rules.lookup("India", "Germany", "tourist")
        raise AssertionError("expected the injected failure")
    except Exception as e:
        assert type(e).__name__ == "ServiceError"
    rule = rules.lookup("India", "Germany", "tourist")
    saved = checklists.save(rule, rules.diff(rule, ["passport"]))
    assert ChecklistService(cfg.data_dir / "saved_checklists.json").verify(saved.checklist_id)
    assert retriever.answer("how much insurance", destination=rule.destination).faq_id == "FAQ-03"


def test_memory_backend_construction():
    assert ChecklistService(None, FailureInjector.from_config("", "")).list() == []
