# -*- mode: python -*-
"""PyInstaller spec for the Franchise Rater Windows executable."""

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).resolve()
BACKEND = ROOT / "backend"
FRONTEND_DIST = ROOT / "frontend" / "dist"

block_cipher = None

# scikit-learn relies on compiled NumPy/SciPy components and dynamically
# imported estimator modules; collect their package data and hidden imports.
sklearn_datas, sklearn_binaries, sklearn_hiddenimports = collect_all("sklearn")
scipy_datas, scipy_binaries, scipy_hiddenimports = collect_all("scipy")
numpy_datas, numpy_binaries, numpy_hiddenimports = collect_all("numpy")

datas = sklearn_datas + scipy_datas + numpy_datas
binaries = sklearn_binaries + scipy_binaries + numpy_binaries
if FRONTEND_DIST.is_dir():
    datas.append((str(FRONTEND_DIST), "frontend_dist"))
# Bundle the backend application package so `import app` works at runtime.
datas.append((str(BACKEND / "app"), "app"))

a = Analysis(
    [str(BACKEND / "launcher.py")],
    pathex=[str(BACKEND), str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=[
        "uvicorn.logging",
        "uvicorn.loops",
        "uvicorn.loops.auto",
        "uvicorn.protocols",
        "uvicorn.protocols.http",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan",
        "uvicorn.lifespan.on",
        "fastapi",
        "starlette",
        "pydantic",
        "httpx",
        "dotenv",
    ] + sklearn_hiddenimports + scipy_hiddenimports + numpy_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "pandas"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FranchiseRater",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="FranchiseRater",
)
