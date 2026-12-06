# Wiring. Builds the DialogueManager and all its parts.

from __future__ import annotations

import logging
from typing import Optional

from visa_assistant.config import Config
from visa_assistant.m1_nlu.extractor import Extractor
from visa_assistant.m1_nlu.llm_client import LLMClient, build_llm
from visa_assistant.m2_dialogue.manager import DialogueManager
from visa_assistant.m2_dialogue.state_store import InMemoryStore, JsonFileStore
from visa_assistant.m3_rules.checklist_service import ChecklistService
from visa_assistant.m3_rules.failure_injection import FailureInjector
from visa_assistant.m3_rules.retriever import Retriever
from visa_assistant.m3_rules.rules_lookup import RulesService
from visa_assistant.m4_response.responder import Responder


# No LLM? Then we just run offline.
def build_assistant(cfg: Optional[Config] = None, llm: Optional[LLMClient] = None,
                    injector: Optional[FailureInjector] = None, use_llm_factory: bool = True) -> DialogueManager:
    cfg = cfg or Config.from_env()
    if llm is None and use_llm_factory:
        try:
            llm = build_llm(cfg)
        except Exception as e:
            logging.getLogger(__name__).warning("LLM unavailable (%s); running offline", e)
    injector = injector or FailureInjector.from_config(cfg.fail_lookup, cfg.fail_save)
    in_memory = cfg.state_backend == "memory"
    manager = DialogueManager(
        extractor=Extractor(llm),
        rules=RulesService(injector=injector),
        checklists=ChecklistService(None if in_memory else cfg.data_dir / "saved_checklists.json", injector),
        retriever=Retriever(),
        responder=Responder(llm, cfg.use_llm_responses),
        store=InMemoryStore() if in_memory else JsonFileStore(cfg.data_dir),
    )
    manager.injector, manager.llm = injector, llm  # handy to have these for demos and tests
    return manager
