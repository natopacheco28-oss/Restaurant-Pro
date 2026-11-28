"""Regresión de los tres fallos generales de UI/impresión.

1. Spinboxes: tamaño cómodo (ancho ≥110 px + padding que respeta las
   flechas) en el componente unificado app/ui/components/spinboxes.py.
2. Selector de color de acento: ColorDialog de qfluentwidgets 1.x exige
   `title` en el constructor (ColorDialog(color, title, parent, …)).
3. Impresión: QPrintDialog/QPrinter viven en PySide6.QtPrintSupport, no en
   QtWidgets — el barrido general detecta imports en el módulo equivocado.
"""
from __future__ import annotations

import ast
import importlib
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


# ======================================================================
# 1. Spinboxes unificados
# ======================================================================

def test_double_spinbox_tiene_tamanio_comodo(qapp):
    from app.ui.components import AppDoubleSpinBox

    spin = AppDoubleSpinBox()
    assert spin.minimumWidth() >= 110
    assert 33 <= spin.minimumHeight() <= 36
    # estilo Fluent propio con padding que respeta los botones ▲/▼ nativos
    assert "padding" in spin.styleSheet()
    # flechas NATIVAS de Qt (siempre responden), no las flotantes de qfw
    assert spin.buttonSymbols() == spin.ButtonSymbols.UpDownArrows


def test_double_spinbox_se_amplia_con_digitos(qapp):
    """Con rango grande el cuadro se ensancha solo (no recorta números)."""
    from app.ui.components import AppDoubleSpinBox

    small = AppDoubleSpinBox()
    small.setRange(0, 365)                      # "365" → 3 dígitos
    wide = AppDoubleSpinBox()
    wide.setRange(0.0, 999999.0)                # "999,999.00"
    wide.setDecimals(2)
    assert wide.minimumWidth() > small.minimumWidth()
    assert wide.minimumWidth() >= 110

    wide.setPrefix("$ ")
    assert wide.minimumWidth() > 170            # el prefijo ocupa más


def test_spinbox_entero_y_fabricas(qapp):
    from app.ui.components import AppSpinBox, make_double_spin, make_int_spin

    spin = AppSpinBox()
    assert spin.minimumWidth() >= 110

    days = make_int_spin(0, 365, 7)
    assert days.value() == 7
    money = make_double_spin(0, 999999.0, 150.5, decimals=2)
    assert money.value() == 150.5
    assert money.minimumWidth() >= 110


def test_todos_los_spinboxes_usan_el_componente():
    """Ningún DoubleSpinBox directo de qfluentwidgets queda en la UI."""
    offenders = []
    for path in (PROJECT_ROOT / "app").rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        if re.search(r"\bDoubleSpinBox\s*\(", source) \
                and "AppDoubleSpinBox" not in source:
            offenders.append(str(path.relative_to(PROJECT_ROOT)))
    assert offenders == []


def test_no_seteditable_en_combos_qfluent():
    """qfw ComboBox no tiene setEditable (rompe en runtime); si se quiere
    texto libre se usa EditableComboBox."""
    for path in (PROJECT_ROOT / "app").rglob("*.py"):
        assert ".setEditable(" not in path.read_text(encoding="utf-8"), \
            str(path.relative_to(PROJECT_ROOT))


# ----------------------------------------------------------------------
# POS: recarga de cuadrícula (FlowLayout.takeAt) y comandas libres
# ----------------------------------------------------------------------

def test_pos_reload_varias_veces_sin_error(qapp):
    """«Todo»/categoría/búsqueda repetidos no revientan: el FlowLayout de
    qfw devuelve el WIDGET en takeAt, no un QLayoutItem."""
    from types import SimpleNamespace


    from qfluentwidgets import FlowLayout

    from app.ui.modules.pos_module import PosModule

    grid = FlowLayout()
    dummy = SimpleNamespace(
        _grid=grid, _search_text="", _category_id=None,
        ctx=SimpleNamespace(catalog=SimpleNamespace(
            list_products=lambda **kwargs: [])),
    )
    PosModule._reload_products(dummy)      # 1.ª vez: agrega «sin productos»
    assert grid.count() == 1
    PosModule._reload_products(dummy)      # antes: AttributeError 'BodyLabel'
    assert grid.count() == 1
    PosModule._reload_products(dummy)      # 3.ª vez, también estable
    assert grid.count() == 1


def test_pos_comanda_libre_en_carrito(qapp):
    """add_free_item agrega renglón sin product_id (checkout lo admite)."""
    from types import SimpleNamespace

    from app.ui.modules.pos_module import PosModule

    cart = []
    refreshed = []

    def fake_refresh(_cart):
        refreshed.append(True)

    dummy = SimpleNamespace(cart=cart, _cart_card=SimpleNamespace(refresh=fake_refresh))
    PosModule.add_free_item(dummy, {
        "name": "Especial del día", "unit_price": 85.5,
        "quantity": 2, "note": "sin chile",
    })
    assert cart == [{
        "product_id": None, "name": "Especial del día",
        "unit_price": 85.5, "quantity": 2.0, "note": "sin chile",
    }]
    assert refreshed


# ----------------------------------------------------------------------
# Logo ESC/POS contenido (estilo ABCell Pro)
# ----------------------------------------------------------------------

def test_logo_rasterizado_contenido():
    """El bitmap queda contenido en logo_px y con ancho múltiplo de 8."""
    import struct

    from app.printing.escpos import raster_logo

    logo = PROJECT_ROOT / "assets" / "logo.png"
    if not logo.exists():
        return
    data = raster_logo(str(logo), 128)
    assert data[:4] == b"\x1d\x76\x30\x00"          # GS v 0
    width, height = struct.unpack("<HH", data[4:8])
    assert width <= 128 and width % 8 == 0
    assert height <= 128
    assert len(data) == 8 + (width // 8) * height


def test_build_escpos_logo_centrado_y_corte():
    """El flujo inicia con ESC @, centra el logo y termina con corte GS V."""
    from app.printing.escpos import build_escpos

    logo = PROJECT_ROOT / "assets" / "logo.png"
    logo_path = str(logo) if logo.exists() else None
    data = build_escpos("HOLA\nMUNDO", logo_path=logo_path,
                        width_chars=32, show_logo=bool(logo_path))
    assert data[:2] == b"\x1b@"                      # ESC @
    assert b"\x1b\x61\x01" in data                   # centro para el logo
    assert data.rstrip().endswith(b"\x1dV\x42\x00")  # corte parcial
    assert b"HOLA\nMUNDO\n" in data                  # texto intacto


# ======================================================================
# 2. Selector de color de acento
# ======================================================================

def test_colordialog_con_titulo_se_construye(qapp):
    """La firma correcta ColorDialog(color, title, parent, enableAlpha)."""
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QWidget

    from qfluentwidgets import ColorDialog

    host = QWidget()                              # parent real (mantener vivo)
    dialog = ColorDialog(QColor("#ff7a1a"), "Elegir color de acento",
                         host, enableAlpha=False)
    assert dialog.color == QColor("#ff7a1a")


def test_accent_invalido_usa_default(qapp):
    """Un hex guardado inválido no debe romper el arranque del tema."""
    from PySide6.QtGui import QColor

    saved = "no-es-un-color"
    color = QColor(saved) if QColor(saved).isValid() else QColor("#ff7a1a")
    assert color.isValid()
    assert color.name(QColor.HexRgb).upper() == "#FF7A1A"


# ======================================================================
# 3. Impresión: módulo Qt correcto
# ======================================================================

def test_qprintdialog_vive_en_qtprintsupport():
    """printer.py importa QPrintDialog de QtPrintSupport (no QtWidgets)."""
    from PySide6.QtPrintSupport import QPrintDialog as _expected

    import app.printing.printer as printer

    assert printer.QPrintDialog is _expected


# ----------------------------------------------------------------------
# Impresión estilo ABCell Pro: detección de papel + realineación
# ----------------------------------------------------------------------

def test_clasificar_formato_papel():
    """Nombres de impresoras/driver y PaperWidth → 58mm/80mm."""
    import app.printing.printer as printer

    assert printer.classify_paper_format("POS-80 thermal") == "80mm"
    assert printer.classify_paper_format("XP-58 receiver") == "58mm"
    assert printer.classify_paper_format("", paper_width_tenths=800) == "80mm"
    assert printer.classify_paper_format("", paper_width_tenths=580) == "58mm"
    assert printer.classify_paper_format("HP LaserJet") == ""


def test_realign_ticket_48_a_32_sin_escalera():
    """Un ticket de 48 columnas se reajusta a 32 sin líneas en escalera."""
    import app.printing.printer as printer

    src = "\n".join([
        "TACOS EL BUEN GUSTO".center(48).rstrip(),
        "=" * 48,
        "Folio: #000077",
        "-" * 48,
        "2 x Tacos de pastor (orden)            $192.00",
        "  » Sin cilantro, con todo",
        "Subtotal                               $367.00",
        "-" * 48,
        "TOTAL                                  $416.18",
        "=" * 48,
        "¡Gracias por su preferencia!".center(48).rstrip(),
    ])
    out = printer.realign_ticket_text(src, 32)

    lines = out.splitlines()
    assert max(len(line) for line in lines) <= 32          # nada excede
    assert lines[1] == "=" * 32                            # separador exacto
    assert lines[3] == "-" * 32
    # El renglón LR conserva etiqueta a la izq e importe al final
    lr = next(l for l in lines if "Subtotal" in l)
    assert lr.startswith("Subtotal") and lr.endswith("$367.00")
    # El párrafo largo se envuelve con sangría
    wrapped = [l for l in lines if l.startswith("  ¡Gracias") or l == "¡Gracias por su preferencia!"]
    assert wrapped


def test_realign_ya_al_ancho_no_cambia():
    import app.printing.printer as printer

    src = "Línea corta\n" + "-" * 32 + "\nTOTAL   $100.00"
    assert printer.realign_ticket_text(src, 32) == src


def test_ticket_source_width():
    import app.printing.printer as printer

    assert printer.ticket_source_width("abc\n" + "-" * 48 + "\nx") == 48


def test_print_sale_ticket_sin_impresora_da_mensaje_claro():
    """Sin impresoras disponibles devuelve (False, mensaje) sin lanzar."""
    from types import SimpleNamespace

    import app.printing.printer as printer

    settings = SimpleNamespace(get=lambda key, default=None: "")
    manager = printer.PrinterManager(settings)
    ok, message = manager.print_sale_ticket("ticket de prueba")
    assert ok is False
    assert "impresora" in message.lower()
    assert "\n" in message  # mensaje de varias líneas, claro y explicativo


# ======================================================================
# REVISIÓN GENERAL: barrido de imports Qt en el módulo equivocado
# ======================================================================

QT_MODULES = {
    "QtCore", "QtGui", "QtWidgets", "QtPrintSupport", "QtCharts",
    "QtNetwork", "QtSvg",
}


def test_ningun_import_qt_en_modulo_equivocado():
    """Verifica que cada nombre importado de PySide6 existe en ese módulo."""
    offenders: list[str] = []
    for path in sorted((PROJECT_ROOT / "app").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or not node.module:
                continue
            if not node.module.startswith("PySide6.Qt"):
                continue
            module_name = node.module.split("Qt")[1] if "Qt" in node.module else ""
            if module_name not in QT_MODULES:
                continue
            try:
                module = importlib.import_module(node.module)
            except ImportError:
                offenders.append(f"{path.name}: no se puede importar {node.module}")
                continue
            for alias in node.names:
                if alias.name == "*":
                    continue
                if not hasattr(module, alias.name):
                    offenders.append(
                        f"{path.relative_to(PROJECT_ROOT)}: {alias.name} "
                        f"no existe en {node.module}")
    assert offenders == [], "\n".join(offenders)


# ======================================================================
# TEMA CLARO ÚNICO (azul corporativo) — fuente única de estilos
# ======================================================================

def test_palette_valores_exactos():
    """La paleta corporativa es exactamente la definida."""
    from app.ui.styles import theme as t

    assert t.ACCENT == "#2563EB"
    assert t.ACCENT_HOVER == "#1D4ED8"
    assert t.ACCENT_PRESSED == "#1E40AF"
    assert t.WINDOW_BG == "#F3F5F8"
    assert t.SURFACE == "#FFFFFF"
    assert t.BORDER == "#D5DBE3"
    assert t.TOPBAR == "#1F3A5F"
    assert t.TEXT == "#1F2937"
    assert t.TEXT_SECONDARY == "#6B7280"
    assert t.SUCCESS == "#16A34A"
    assert t.DANGER == "#DC2626"
    assert t.WARNING == "#D97706"
    assert t.DISABLED_BG == "#E5E7EB"
    assert t.DISABLED_TEXT == "#9CA3AF"
    assert t.FONT_FAMILY == "Segoe UI"


def test_no_queda_modo_oscuro_en_la_ui_de_widgets():
    """La UI de widgets (legada) sigue siendo SOLO tema claro.

    La nueva interfaz QML (app/bridge + app/qml) SÍ tiene tema oscuro y
    claro (ver tests/test_bridge.py); esta regla aplica únicamente a
    app/ui, donde no debe existir modo oscuro ni Fluent Theme.DARK.
    """
    prohibidos = ("isDarkTheme", "ChartThemeDark", "Theme.DARK",
                  "Theme.AUTO", '"dark"', "'dark'", "setThemeColor(\n")
    offenders = []
    for path in (PROJECT_ROOT / "app" / "ui").rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        for token in prohibidos:
            if token in source:
                offenders.append(f"{path.name}: {token}")
    assert offenders == [], "\n".join(offenders)


def test_unico_archivo_de_colores_en_widgets():
    """En la UI de widgets los hex viven SOLO en theme.py/qss/spinboxes.

    La interfaz QML define su paleta en app/bridge/controllers.py (claro y
    oscuro conmutables) y los componentes QML consumen tokens, no hex.
    """
    permitidos = {"theme.py", "theme.qss", "spinboxes.py"}
    offenders = []
    for path in (PROJECT_ROOT / "app" / "ui").rglob("*.py"):
        if path.name in permitidos:
            continue
        source = path.read_text(encoding="utf-8")
        if re.search(r'"#[0-9a-fA-F]{6}"', source):
            offenders.append(str(path.relative_to(PROJECT_ROOT)))
    assert offenders == [], "\n".join(offenders)


def test_theme_qss_existe_y_carga():
    qss = PROJECT_ROOT / "app" / "ui" / "styles" / "theme.qss"
    assert qss.exists()
    contenido = qss.read_text(encoding="utf-8")
    assert "#F3F5F8" in contenido
    assert "#2563EB" in contenido or "37, 99, 235" in contenido


def test_spinbox_usa_acento_corporativo(qapp):
    from app.ui.components import AppDoubleSpinBox

    spin = AppDoubleSpinBox()
    assert "#2563EB" in spin.styleSheet()
    assert "rgba(37, 99, 235" in spin.styleSheet()


def test_apply_light_palette(qapp):
    """apply_light_palette fija la QPalette clara (y Fusion si existe)."""
    from PySide6.QtGui import QColor, QPalette

    from app.ui.styles.theme import apply_light_palette

    apply_light_palette(qapp)
    palette = qapp.palette()
    assert palette.color(QPalette.ColorRole.Window) == QColor("#F3F5F8")
    assert palette.color(QPalette.ColorRole.Highlight) == QColor("#2563EB")
