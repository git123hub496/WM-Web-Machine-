# PyInstaller spec: bundle FastAPI backend and static frontend into one executable.
from PyInstaller.utils.hooks import collect_submodules
hidden = collect_submodules("uvicorn") + collect_submodules("fastapi") + collect_submodules("psutil")
a = Analysis(
    ["avm_backend_entry.py"],
    pathex=["."],
    binaries=[],
    datas=[("backend/catalog.json", "backend"), ("frontend", "frontend")],
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="avm-backend", console=False)
