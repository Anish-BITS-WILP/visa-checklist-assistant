# Settings come from env vars, or .env if it's there.

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent


# read KEY=VALUE from .env, but never override what's already set
def load_dotenv(path: Path | None = None) -> None:
    path = path or PROJECT_DIR / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass
class Config:
    llm_provider: str = "gemini"  # gemini, or heuristic to skip the LLM
    gemini_model: str = "gemini-3.1-flash-lite"
    temperature: float = 0.0
    use_llm_responses: bool = True  # off = always use the plain templates
    data_dir: Path = field(default_factory=lambda: PROJECT_DIR / "data")
    state_backend: str = "file"  # file or memory
    fail_lookup: str = ""  # fake failures, e.g. "error:2" = fail twice
    fail_save: str = ""

    @classmethod
    def from_env(cls) -> "Config":
        load_dotenv()
        env = os.environ.get
        data_dir = Path(env("DATA_DIR", "data"))
        if not data_dir.is_absolute():
            data_dir = PROJECT_DIR / data_dir
        return cls(
            llm_provider=(env("LLM_PROVIDER") or "gemini").lower(),
            gemini_model=env("GEMINI_MODEL") or cls.gemini_model,
            temperature=float(env("LLM_TEMPERATURE") or 0),
            use_llm_responses=(env("USE_LLM_RESPONSES") or "true").lower() == "true",
            data_dir=data_dir,
            state_backend=(env("STATE_BACKEND") or "file").lower(),
            fail_lookup=env("FAIL_LOOKUP", ""),
            fail_save=env("FAIL_SAVE", ""),
        )
