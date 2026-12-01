# -*- mode: python ; coding: utf-8 -*-
"""Spec de PyInstaller para Restaurante Pro (Windows).

Genera una carpeta portable `dist/RestaurantePro/` con:
    RestaurantePro.exe
    _internal/            (runtime de Python + Qt + QML + assets)
Los datos del usuario se crean JUNTO al exe (carpetas data/ y backups/),
por eso se usa modo onedir y no onefile.

Comando:  pyinstaller restaurante_pro.spec --noconfirm

Notas de empaquetado QML:
- El hook integrado de PyInstaller para PySide6.QtQml recoge el árbol
  `qml/` completo (módulos QtQuick/Controls/Basic, QtCharts, Dialogs…) y
  los binarios de cada plugin QML con sus dependencias, colocándolos en
  `PySide6/qml` dentro del bundle, donde Qt los encuentra.
- Los hiddenimports de QtQml/QtQuick/QtQuickControls2/QtCharts son
  OBLIGATORIOS: sin ellos no se disparan los hooks ni se incluyen las
  librerías Qt6Quick*/Qt6Charts*.
"""
import sys

WIN = sys.platform.startswith("win")

# ── Datos base: assets del usuario + interfaz QML ────────────────────────
datas = [
    ("assets", "assets"),
    ("app/qml", "app/qml"),
]

# ── DLL de render/raster de Qt Quick en Windows (RHI: D3D11 + fallbacks) ──
# Seguro adicional: si el hook base no las incluyera, Qt Quick no tendría
# render de software y fallaría en equipos sin D3D11/GL.
if WIN:
    from pathlib import Path  # noqa: E402

    import PySide6  # noqa: E402

    _pyside_dir = Path(PySide6.__file__).resolve().parent
    binaries = []
    for dll in ("opengl32sw.dll", "d3dcompiler_47.dll", "libEGL.dll",
                "libGLESv2.dll"):
        candidate = _pyside_dir / dll
        if candidate.exists():
            binaries.append((str(candidate), "PySide6"))
else:
    binaries = []

# win32print/win32api solo se usan en Windows (impresión RAW ESC/POS)
# QtPrintSupport queda incluido explícitamente (QPrinter) y la UI QML
# requiere QtQml/QtQuick/QuickControls2 y QtCharts (estadísticas)
hiddenimports = [
    "PySide6.QtPrintSupport",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuickControls2",
    "PySide6.QtCharts",
]
# zeroconf (mDNS) trae submódulos compilados con Cython que se importan
# entre sí desde código nativo: PyInstaller no los ve todos por análisis.
from PyInstaller.utils.hooks import collect_submodules  # noqa: E402

hiddenimports += collect_submodules("zeroconf") + ["ifaddr", "app.core.network.broadcast",
                                                 "app.core.network.netinfo"]
if WIN:
    hiddenimports += [
        "win32print",
        "win32api",
        "win32con",
        "pywintypes",
    ]

a = Analysis(
    ["main_qml.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "unittest",
        "pydoc_data",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.Qt3DCore",
        "PySide6.Qt3DRender",
        "PySide6.Qt3DQuick",
        "PySide6.QtWebSockets",
        "PySide6.QtNetworkAuth",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="RestaurantePro",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,               # app de escritorio sin consola
    icon="assets/icon.ico" if WIN else None,
    version=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="RestaurantePro",
)
