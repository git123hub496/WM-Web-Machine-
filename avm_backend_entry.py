import os
import sys
from pathlib import Path

# Make bundled resources resolve from the PyInstaller extraction directory.
if getattr(sys, "frozen", False):
    os.chdir(sys._MEIPASS)

import uvicorn
uvicorn.run("backend.main:app", host="127.0.0.1", port=int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8765, log_level="warning")
