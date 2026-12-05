"""Load committed defaults, then local secrets.

``.env.example`` is safe to commit (hosts, models, llama-server path).
``.env`` is gitignored and should hold ``OPENROUTER_API_KEY`` (and any
local overrides). Secrets win when both files set the same name.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from dotenv import load_dotenv


def load_app_env(root: Path, *, secret_file: Optional[Path] = None) -> None:
    """Load ``.env.example`` then ``.env`` (override) from ``root``."""
    example = root / ".env.example"
    secret = secret_file if secret_file is not None else root / ".env"
    if example.is_file():
        load_dotenv(example)
    load_dotenv(secret, override=True)
