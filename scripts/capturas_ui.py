"""Capturas de la interfaz para revisión visual (QA de diseño).

Arranca la interfaz QML REAL fuera de pantalla, recorre los módulos del
menú en uno o varios tamaños de ventana (unidades LÓGICAS) y guarda una
captura PNG por módulo y tamaño. Útil para revisar alineaciones, textos
cortados y el comportamiento responsivo sin abrir la aplicación.

Uso:
    python scripts/capturas_ui.py --out capturas --sizes 1440x900,1280x720 \
        [--pages inicio,pos] [--scale 1.25] [--compact]

`--scale` simula el escalado de Windows (QT_SCALE_FACTOR): la captura sale
en píxeles físicos (p. ej. 1280×720 lógicos al 150 % → 1920×1080).
Usa los datos de la carpeta `data/` del programa: ejecútalo sobre una
copia de prueba, nunca sobre los datos reales del restaurante.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="capturas")
    parser.add_argument("--sizes", default="1440x900")
    parser.add_argument("--pages", default="all")
    parser.add_argument("--scale", default="")
    parser.add_argument("--compact", action="store_true",
                        help="menú lateral contraído")
    parser.add_argument("--delay", type=int, default=700,
                        help="ms de espera por captura")
    args = parser.parse_args()

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    if args.scale:
        os.environ["QT_SCALE_FACTOR"] = args.scale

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
    engine.addImportPath(str(qml_dir))
    bridge = install(ctx, engine)  # noqa: F841 — vivo mientras dure
    engine.load(QUrl.fromLocalFile(str(qml_dir / "pages" / "MainWindow.qml")))
    if not engine.rootObjects():
        print("FALLO: la interfaz no cargó")
        return 1
    root = engine.rootObjects()[0]

    nav = root.property("navOrder")
    if hasattr(nav, "toVariant"):
        nav = nav.toVariant()
    order = [str(k) for k in (nav or [])]
    if not order:
        order = ["inicio"]
    pages = order if args.pages == "all" else [p.strip() for p in args.pages.split(",")]
    sizes = []
    for chunk in args.sizes.split(","):
        w, _, h = chunk.lower().partition("x")
        sizes.append((int(w), int(h)))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.compact:
        root.setProperty("userCompact", True)

    jobs = [(w, h, p) for (w, h) in sizes for p in pages]
    state = {"i": 0}

    def step() -> None:
        if state["i"] >= len(jobs):
            app.quit()
            return
        w, h, page = jobs[state["i"]]
        key, _, tab = page.partition("#")   # "configuracion#3" → pestaña interna 3
        root.setProperty("width", w)
        root.setProperty("height", h)
        root.setProperty("currentKey", key)
        if tab:
            def _select_tab() -> None:
                from PySide6.QtCore import Q_ARG, Q_RETURN_ARG, QMetaObject, Qt

                try:
                    item = QMetaObject.invokeMethod(
                        root, "pageItem", Qt.DirectConnection,
                        Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", key))
                    if hasattr(item, "toVariant"):
                        item = item.toVariant()
                    if item is not None:
                        item.setProperty("innerTab", int(tab))
                except Exception as exc:  # noqa: BLE001
                    print(f"AVISO: no se pudo elegir la pestaña {tab}: {exc}")
            QTimer.singleShot(max(200, args.delay // 2), _select_tab)
        QTimer.singleShot(args.delay + (300 if tab else 0), lambda: shoot(w, h, page))

    def shoot(w: int, h: int, page: str) -> None:
        image = root.grabWindow()
        suffix = f"_x{args.scale}" if args.scale else ""
        key, _, tab = page.partition("#")
        label = f"{key}-t{tab}" if tab else key
        name = out / f"{w}x{h}{suffix}_{order.index(key) if key in order else 99:02d}_{label}.png"
        image.save(str(name))
        print(f"OK  {name}")
        state["i"] += 1
        step()

    QTimer.singleShot(1500, step)
    app.exec()
    engine.clearSingletons()
    return 0


if __name__ == "__main__":
    sys.exit(main())
