"""Restaurante Pro — punto de entrada de la interfaz QML (Qt Quick).

Interfaz gráfica en QML: navegación, animaciones, tablas, formularios y
modales viven en `app/qml/`; Python conserva toda la lógica de negocio
(services + bridge de controladores/modelos Qt).

Ejecutar en desarrollo:  python main_qml.py
El .exe de Windows se genera con GitHub Actions + PyInstaller
(ver .github/workflows/build.yml y restaurante_pro.spec).

Variables de diagnóstico (solo desarrollo/CI, jamás producción):
    RESTPRO_SMOKE=/ruta/captura.png  → toma una captura al cargar y sale
                                       (usado por scripts/smoke_qml.py y CI;
                                       implícitamente salta el login)
    RESTPRO_SKIP_LOGIN=1             → entra directo a la interfaz
"""
from __future__ import annotations

import os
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

SMOKE_OUT = os.environ.get("RESTPRO_SMOKE", "")


def _qml_dir() -> Path:
    """Carpeta con los archivos .qml (dev o recursos empaquetados)."""
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        base = Path(meipass) if meipass else PROJECT_ROOT / "_internal"
        return base / "app" / "qml"
    return PROJECT_ROOT / "app" / "qml"


def _show_fatal(title: str, detail: str) -> None:
    """Muestra SIEMPRE los errores de arranque (jamás cerrarse en silencio)."""
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox

        if QApplication.instance() is None:
            QApplication([])
        QMessageBox.critical(None, title, detail)
    except Exception:
        pass
    try:
        import logging

        logging.getLogger("restaurante").error("%s\n%s", title, detail)
    except Exception:
        pass


def _selftest_mdns(out_path: str) -> int:
    """Diagnóstico de empaquetado (CI): ¿el EXE trae zeroconf/ifaddr?

    No abre ventanas ni toca datos ni la red: solo importa la biblioteca
    (incluidos sus módulos compilados), arma un ServiceInfo como el real y
    escribe el resultado en `out_path`. Código 0 = correcto.
    """
    lines = []
    code = 0
    try:
        import ifaddr  # noqa: F401
        import zeroconf
        from zeroconf import IPVersion, ServiceInfo, Zeroconf  # noqa: F401

        from app.core.network import discovery

        info = discovery._default_service_info(
            5510, discovery.instance_name("Caja"), "restaurantpro-ci.local.",
            ["192.168.1.50"])
        lines.append(f"zeroconf {zeroconf.__version__} OK")
        lines.append(f"servicio {info.name} puerto {info.port} TXT {info.properties}")
        from app.core.network import netinfo

        raw, source = netinfo.collect_raw()
        real, discarded = netinfo.select(raw, netinfo.route_primary_ipv4())
        lines.append(f"red: fuente {source}, {len(raw)} IPv4 leidas")
        for a in real:
            lines.append(f"  IP real {a.ip}/{a.prefix} {a.kind_label} ({a.adapter_alias}; "
                         f"{a.description}) puerta={a.has_default_gateway} "
                         f"metrica={a.route_metric}" + (" PRINCIPAL" if a.primary else ""))
        for d in discarded:
            lines.append(f"  descartado: {d['adapter']} {d['ip']} - {d['reason']}")
        if not real:
            lines.append("  Sin red local")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"ERROR: {type(exc).__name__}: {exc}")
        code = 3
    # Detección por broadcast UDP dentro del EXE: respuesta real por socket
    try:
        import json as _json
        import socket as _socket

        from app.core.network import broadcast, discovery

        real_ips = discovery.local_ipv4_addresses()
        resp = broadcast.BroadcastResponder(None, force_enabled=True, udp_port=0,
                                            tcp_port=lambda: 5510,
                                            name=lambda: "Restaurant Pro - CI",
                                            # sin red real el responder calla:
                                            # para esta prueba se usa una IP fija
                                            addresses=lambda: real_ips or ["192.168.1.50"])
        if not resp.start():
            raise RuntimeError(resp.status().get("message"))
        try:
            targets = [("127.0.0.1", True)] + [
                (ip, False) for ip in real_ips]
            for ip, required in targets:
                sock = _socket.socket(_socket.AF_INET, _socket.SOCK_DGRAM)
                sock.settimeout(3)
                try:
                    sock.sendto(b'{"action":"discover","app":"restaurant-pro"}',
                                (ip, resp.udp_port))
                    data, src = sock.recvfrom(4096)
                    reply = _json.loads(data)
                    lines.append(f"broadcast {ip}: respuesta de {src[0]} -> "
                                 f"{reply.get('name')} ip={reply.get('ip')} "
                                 f"puerto={reply.get('port')}")
                    if reply.get("app") != "restaurant-pro":
                        raise RuntimeError("respuesta inesperada")
                except Exception as exc:  # noqa: BLE001
                    lines.append(f"broadcast {ip}: sin respuesta ({exc})")
                    if required:
                        raise
                finally:
                    sock.close()
        finally:
            resp.stop()
        lines.append("broadcast UDP OK")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"ERROR broadcast: {type(exc).__name__}: {exc}")
        code = code or 4
    try:
        Path(out_path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError:
        pass
    return code


def main() -> int:
    if os.environ.get("RESTPRO_SELFTEST_MDNS"):
        return _selftest_mdns(os.environ["RESTPRO_SELFTEST_MDNS"])
    # Política HiDPI antes de crear la aplicación
    from PySide6.QtCore import Qt, QTimer, QUrl, qInstallMessageHandler
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    # Icono propio en la barra de tareas de Windows: sin AppUserModelID,
    # Windows agrupa/identifica mal la ventana (icono genérico o sin icono).
    if sys.platform.startswith("win"):
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "RestaurantePro.App.1")
        except Exception:
            pass

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    # Estilo de controles Basic: permite personalizar 100% la apariencia.
    # Si el módulo no estuviera disponible, el estilo se fija por entorno
    # para no abortar el arranque con una excepción invisible.
    try:
        from PySide6.QtQuickControls2 import QQuickStyle

        QQuickStyle.setStyle("Basic")
    except Exception:
        os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

    app = QApplication(sys.argv)

    from app.application import (  # noqa: E402 (tras QApplication)
        build_context,
        check_write_permissions,
        setup_logging,
    )
    from app.core.paths import icon_asset_path  # noqa: E402
    from app.version import APP_DESCRIPTION, APP_NAME, APP_VERSION  # noqa: E402

    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(f"{APP_NAME} — {APP_DESCRIPTION}")
    app.setApplicationVersion(APP_VERSION)
    # El icono debe quedar también en la VENTANA (barra de tareas / Alt+Tab)
    window_icon = QIcon(str(icon_asset_path()))
    app.setWindowIcon(window_icon)

    setup_logging()
    from app.application import log  # noqa: E402

    if not check_write_permissions():
        return 1

    try:
        build_context()
    except Exception as exc:  # noqa: BLE001 — visible para el usuario
        detail = f"No se pudieron inicializar los servicios.\n\n{exc}"
        log.exception("build_context falló")
        _show_fatal("Error al iniciar Restaurante Pro", detail)
        return 1

    # Captura de advertencias/errores de QML: quedan en el log y, si la
    # interfaz no llega a cargar, se muestran en un diálogo (nada silencioso).
    qml_messages: list[str] = []

    def _qml_message(mode, context, message) -> None:
        qml_messages.append(str(message))

    qInstallMessageHandler(_qml_message)

    from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

    from app.bridge.registry import install  # noqa: E402
    from app.context import ctx  # noqa: E402

    engine = QQmlApplicationEngine()
    qml_path = _qml_dir()
    engine.addImportPath(str(qml_path))

    bridge = install(ctx, engine)

    main_qml_file = qml_path / "pages" / "MainWindow.qml"
    login_qml_file = qml_path / "pages" / "LicenseLogin.qml"

    def _load_main_window() -> bool:
        """Carga la interfaz principal. IMPORTANTE: QUrl.fromLocalFile —
        con QUrl(str) Windows interpreta "C:" como esquema y la carga
        falla en silencio."""
        engine.load(QUrl.fromLocalFile(str(main_qml_file)))
        if not engine.rootObjects():
            detail = "\n".join(qml_messages[-15:]) or "sin detalles del motor QML"
            _show_fatal(
                "Error al iniciar la interfaz",
                f"No se pudo cargar la interfaz gráfica.\n\n{detail}\n\n"
                f"Archivo: {main_qml_file}\n"
                f"Más detalle en data/logs/app.log",
            )
            return False
        return True

    # Inicio de sesión LOCAL sin internet (licencia vinculada al HWID de
    # esta PC). El humo de CI / diagnóstico entra directo a la interfaz.
    skip_login = bool(SMOKE_OUT) or os.environ.get("RESTPRO_SKIP_LOGIN") == "1"
    if skip_login:
        if not _load_main_window():
            return 1
    else:
        engine.load(QUrl.fromLocalFile(str(login_qml_file)))
        if not engine.rootObjects():
            detail = "\n".join(qml_messages[-15:]) or "sin detalles del motor QML"
            _show_fatal(
                "Error al iniciar la interfaz",
                f"No se pudo cargar la ventana de inicio de sesión.\n\n{detail}\n\n"
                f"Archivo: {login_qml_file}\n"
                f"Más detalle en data/logs/app.log",
            )
            return 1
        main_loaded: dict[str, bool] = {"ok": False}

        def _on_login_accepted() -> None:
            if main_loaded["ok"]:
                return
            if not _load_main_window():
                app.quit()
                return
            main_loaded["ok"] = True

        engine.rootObjects()[-1].loginAccepted.connect(_on_login_accepted)

    # El puente debe sobrevivir al final de main() (evita GC)
    app._bridge = bridge  # type: ignore[attr-defined]

    # Icono en la ventana QML también (por si el tema no hereda el del app)
    try:
        engine.rootObjects()[-1].setIcon(window_icon)
    except Exception:
        pass

    # Respaldo automático al cerrar (Copias de seguridad → «al cerrar»).
    # Nunca impide el cierre: cualquier fallo solo queda en el log.
    def _backup_on_close() -> None:
        if SMOKE_OUT:
            return
        try:
            from app.context import ctx as _ctx

            if bool(_ctx.settings.get("backup.auto_on_close", True)):
                dest = _ctx.backup.backup_now("auto")
                log.info("Respaldo automático al cerrar: %s", dest)
        except Exception as exc:  # noqa: BLE001
            log.warning("Respaldo automático al cerrar falló: %s", exc)

    app.aboutToQuit.connect(_backup_on_close)

    # Retira el anuncio mDNS y detiene el servidor de comandas al cerrar
    from app.application import shutdown_network  # noqa: E402

    app.aboutToQuit.connect(shutdown_network)

    if SMOKE_OUT:
        out = Path(SMOKE_OUT)

        def _smoke_capture() -> None:
            try:
                root = engine.rootObjects()[0]
                image = root.grabWindow()
                out.parent.mkdir(parents=True, exist_ok=True)
                image.save(str(out))
                log.info("SMOKE captura guardada en %s", out)
            except Exception as exc:  # noqa: BLE001
                log.error("SMOKE captura falló: %s", exc)
            app.quit()

        QTimer.singleShot(2500, _smoke_capture)
        QTimer.singleShot(15000, app.quit)

    return app.exec()


def run() -> int:
    """Punto de entrada: cualquier error de arranque es VISIBLE."""
    try:
        return main()
    except Exception:
        import traceback

        text = traceback.format_exc()
        _show_fatal("Error al iniciar Restaurante Pro", text[-2000:])
        return 1


if __name__ == "__main__":
    raise SystemExit(run())
