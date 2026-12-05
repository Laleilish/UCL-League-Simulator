# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

project = Path(SPECPATH)

streamlit_submodules = collect_submodules(
    "streamlit",
    filter=lambda name: not name.startswith(("streamlit.testing", "streamlit.hello")),
)


def add_data(source: str, destination: str) -> tuple[str, str]:
    return str(project / source), destination


datas = [
    add_data("app.py", "."),
    add_data(".streamlit/config.toml", ".streamlit"),
    add_data("ui/templates", "ui/templates"),
    add_data("assets", "assets"),
    add_data("data/Dataset Gabungan/matches.csv", "data/Dataset Gabungan"),
    add_data("data/Dataset Gabungan/backtest_2025_26.csv", "data/Dataset Gabungan"),
    add_data("data/UEFA", "data/UEFA"),
    add_data("data/UCL/ucl_2026_27_teams.csv", "data/UCL"),
    *collect_data_files("streamlit"),
    *copy_metadata("streamlit"),
]


a = Analysis(
    [str(project / "launch_app.py")],
    pathex=[str(project)],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "app",
        "core.pipeline",
        "core.ratings",
        "core.simulate",
        "core.backtest",
        "core.stats",
        "core.aliases",
        "core.uefa",
        "ui.components",
        "ui.navbar",
        "ui.state",
        "ui.theme",
        "ui.logos",
        "ui.tables",
        "ui.charts",
        "ui.pitch",
        "views.about",
        "views.dashboard",
        "views.head_to_head",
        "views.metodologi",
        "views.simulator",
        "views.statistik",
        "views.tabel",
        "streamlit",
        *streamlit_submodules,
        "uvicorn.logging",
        "uvicorn.loops.auto",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan.on",
        "scipy.special._ufuncs",
        "scipy.special._ufuncs_cxx",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "tkinter", "_tkinter", "IPython", "jupyter"],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SiKupingBesar",
    icon=str(project / "assets" / "logos" / "logo-app-icon.ico"),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="SiKupingBesar",
)
