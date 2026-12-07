"""Load the gitignored project ``.env``.

``.env.example`` is only a template for a new machine. The running app
does not read it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from dotenv import load_dotenv


def load_app_env(root: Path, *, secret_file: Optional[Path] = None) -> None:
    """Load ``.env`` from ``root``. Missing file leaves the process environment unchanged."""
    secret = secret_file if secret_file is not None else root / ".env"
    if secret.is_file():
        load_dotenv(secret, override=True)
