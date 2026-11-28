"""Restaurante Pro — punto de entrada de la interfaz QML (Qt Quick).

Interfaz gráfica en QML: navegación, animaciones, tablas, formularios y
modales viven en `app/qml/`; Python conserva toda la lógica de negocio
(services + bridge de controladores/modelos Qt).

Ejecutar en desarrollo:  python main_qml.py
El .exe de Windows se genera con GitHub Actions + PyInstaller
(ver .github/workflows/build.yml y restaurante_pro.spec).
"""
from __future__ import annotations

import sys
from pathlib import Path

# Raíz portable: junto al ejecutable cuando está congelado (PyInstaller),
# nunca el cwd (requisito del proyecto).
if getattr(sys, "frozen", False):
    PROJECT_ROOT = Path(sys.executable).resolve().parent
else:
    PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _qml_dir() -> Path:
    """Carpeta con los archivos .qml (dev o recursos empaquetados)."""
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        base = Path(meipass) if meipass else (
            PROJECT_ROOT / "_internal")
        return base / "app" / "qml"
    return PROJECT_ROOT / "app" / "qml"


def main() -> int:
    # Política HiDPI antes de crear la aplicación
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    # Estilo de controles Basic: permite personalizar 100% la apariencia
    from PySide6.QtQuickControls2 import QQuickStyle

    QQuickStyle.setStyle("Basic")

    app = QApplication(sys.argv)

    from app.application import (  # noqa: E402 (tras QApplication)
        build_context,
        check_write_permissions,
        setup_logging,
    )
    from app.version import APP_DESCRIPTION, APP_NAME, APP_VERSION
    from app.core.paths import icon_asset_path

    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(f"{APP_NAME} — {APP_DESCRIPTION}")
    app.setApplicationVersion(APP_VERSION)
    app.setWindowIcon(QIcon(str(icon_asset_path())))

    setup_logging()
    if not check_write_permissions():
        return 1
    build_context()

    # Recursos compilados (frozen) y registro del puente Python → QML
    try:
        import app.qml_rc as _qml_rc  # type: ignore  # recursos compilados

        assert _qml_rc is not None
        main_qml_url = "qrc:/qml/pages/MainWindow.qml"
    except ImportError:
        main_qml_url = ""

    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlApplicationEngine

    from app.bridge.registry import install
    from app.context import ctx

    engine = QQmlApplicationEngine()
    qml_path = _qml_dir()
    engine.addImportPath(str(qml_path))

    bridge = install(ctx, engine)

    if not main_qml_url:
        main_qml_url = str(qml_path / "pages" / "MainWindow.qml")
    engine.load(QUrl(main_qml_url))

    if not engine.rootObjects():
        from app.application import log

        log.error("No se pudo cargar la interfaz QML: %s", main_qml_url)
        return 1

    # El puente debe sobrevivir al final de main() (evita GC)
    app._bridge = bridge  # type: ignore[attr-defined]
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
