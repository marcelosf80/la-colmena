"""Entry point used by the Windows PyInstaller build."""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    # Keep runtime data and logs beside the installed application.
    os.chdir(Path(sys.executable).resolve().parent)

from app.main import app
import uvicorn


if __name__ == "__main__":
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
