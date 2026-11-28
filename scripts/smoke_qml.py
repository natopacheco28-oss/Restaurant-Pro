"""Prueba de humo de la interfaz QML (Qt Quick).

Arranca la aplicación REAL (main_qml) en modo offscreen con el backend de
software, espera a que cargue la ventana, toma una captura PNG y sale.
Detecta errores de sintaxis QML, propiedades inexistentes en el puente y
problemas de arranque antes de llegar a Windows.

Variables: QT_QPA_PLATFORM=offscreen  QT_QUICK_BACKEND=software
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

OUT_PNG = Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT_ROOT / "data" / "logs" / "smoke_qml.png"


def main() -> int:
    from PySide6.QtCore import QTimer, QUrl
    from PySide6.QtQuickControls2 import QQuickStyle
    from PySide6.QtWidgets import QApplication

    QQuickStyle.setStyle("Basic")
    app = QApplication([])

    from app.application import build_context, setup_logging

    setup_logging()
    build_context()

    from PySide6.QtQml import QQmlApplicationEngine

    from app.bridge.registry import install
    from app.context import ctx

    engine = QQmlApplicationEngine()
    qml_dir = PROJECT_ROOT / "app" / "qml"
    engine.addImportPath(str(qml_dir.resolve()))

    bridge = install(ctx, engine)  # referencia viva mientras el motor carga

    engine.load(QUrl.fromLocalFile(str(qml_dir / "pages" / "MainWindow.qml")))
    if not engine.rootObjects():
        print("FALLO: la interfaz QML no cargó (revisa los warnings arriba)")
        return 1

    root = engine.rootObjects()[0]
    width = float(root.property("width") or 0)
    height = float(root.property("height") or 0)
    print(f"OK      ventana QML: {root.metaObject().className()} "
          f"{width:.0f}x{height:.0f} · puente "
          f"{bridge.bridge.app_name()} v{bridge.bridge.app_version()}")

    captured = {"png": None}

    def capture() -> None:
        try:
            image = root.grabWindow()
            if not image.isNull():
                OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
                image.save(str(OUT_PNG))
                captured["png"] = str(OUT_PNG)
        except Exception as exc:  # noqa: BLE001
            print(f"aviso: captura no disponible: {exc}")
        app.quit()

    QTimer.singleShot(2200, capture)
    app.exec()
    engine.clearSingletons()

    if captured["png"]:
        print(f"OK      captura guardada en {captured['png']}")
    print("\nSmoke QML completado ✔")
    return 0


if __name__ == "__main__":
    sys.exit(main())
