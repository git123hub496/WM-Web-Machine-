import os
import sys

# PyInstaller extracts bundled Python modules and data into _MEIPASS.
# Make that directory the working directory and import the ASGI app directly.
# Using the string "backend.main:app" makes Uvicorn re-import the module by
# name, which can fail in frozen builds even when PyInstaller bundled it.
if getattr(sys, "frozen", False):
    bundle_dir = sys._MEIPASS
    os.chdir(bundle_dir)
    if bundle_dir not in sys.path:
        sys.path.insert(0, bundle_dir)

from backend.main import app
import uvicorn

port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8765
uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")
