from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("DORMANCY_DATA", ROOT / "data"))
DB_PATH = Path(os.environ.get("DORMANCY_DB", DATA / "dormancy.db"))
WEB = Path(__file__).resolve().parent / "web"
