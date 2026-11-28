"""Sistema de estilos de Restaurante Pro — UN SOLO TEMA (claro profesional).

Todos los colores, tipografía y medidas de la interfaz salen de aquí
(`theme.py` + `theme.qss`). NO existe modo oscuro: el programa se ve claro
aunque Windows esté en modo oscuro (se fuerza en `application.py` con
estilo Fusion, QPalette claro y esquema de color Light).

Paleta «azul corporativo»:
- Acento y botón principal: #2563EB (hover #1D4ED8, presionado #1E40AF)
- Fondo de ventana: #F3F5F8 · Tarjetas y campos: #FFFFFF
- Bordes: #D5DBE3 (1 px) · Barra superior: #1F3A5F con texto blanco
- Texto principal #1F2937 · Secundario #6B7280
- Éxito #16A34A · Peligro #DC2626 · Advertencia #D97706
- Deshabilitado: fondo #E5E7EB, texto #9CA3AF
- Foco por teclado: anillo de 2 px en #2563EB
"""
from __future__ import annotations

from PySide6.QtGui import QColor

# ---------------------------------------------------------------------
# Colores base (fuente única de verdad)
# ---------------------------------------------------------------------
ACCENT = "#2563EB"            # acento y botón principal
ACCENT_HOVER = "#1D4ED8"
ACCENT_PRESSED = "#1E40AF"

TOPBAR = "#1F3A5F"            # barra superior
TOPBAR_TEXT = "#FFFFFF"

WINDOW_BG = "#F3F5F8"         # fondo de la ventana
SURFACE = "#FFFFFF"           # tarjetas y campos
BORDER = "#D5DBE3"            # bordes 1 px

TEXT = "#1F2937"              # texto principal
TEXT_SECONDARY = "#6B7280"    # texto secundario

SUCCESS = "#16A34A"
DANGER = "#DC2626"
WARNING = "#D97706"

DISABLED_BG = "#E5E7EB"
DISABLED_TEXT = "#9CA3AF"

FOCUS_RING = "2px solid #2563EB"

# Compatibilidad con nombres históricos usados en el proyecto
COLOR_OK = SUCCESS
COLOR_WARN = WARNING
COLOR_ERROR = DANGER

DEFAULT_ACCENT = ACCENT


def qcolor(name: str) -> QColor:
    """QColor desde una constante del tema (para APIs que no aceptan str)."""
    return QColor(name)


# ---------------------------------------------------------------------
# Tipografía (Segoe UI) y medidas
# ---------------------------------------------------------------------
FONT_FAMILY = "Segoe UI"
FONT_SIZE_NORMAL = 14          # px — texto normal
FONT_SIZE_SECONDARY = 12       # px — secundario/caption
FONT_SIZE_TITLE = 18           # px — títulos de pantalla (peso medio)

TOPBAR_HEIGHT = 48             # px — barra superior
CARD_RADIUS = 8                # px — radio de tarjetas
CARD_BORDER = 1                # px — borde de tarjetas
CARD_PADDING = 12              # px — padding interior (12–16)
PAGE_MARGIN = 16               # px — márgenes del contenido


def apply_light_palette(app) -> None:
    """Fuerza el esquema CLARO en la aplicación, sin importar Windows.

    - Estilo base Fusion (predecible en cualquier equipo).
    - QPalette claro explícito con la paleta corporativa.
    - Esquema de color Light (Qt ≥ 6.5) para que los estilos nativos no
      se inviertan con el modo oscuro del sistema.
    """
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPalette
    from PySide6.QtWidgets import QStyleFactory

    fusion = QStyleFactory.create("Fusion")
    if fusion is not None:
        app.setStyle(fusion)

    # Esquema de color claro (si la versión de Qt lo permite)
    try:
        hints = app.styleHints()
        if hasattr(hints, "setColorScheme"):
            hints.setColorScheme(Qt.ColorScheme.Light)
    except Exception:
        pass

    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(WINDOW_BG))
    palette.setColor(QPalette.ColorRole.Base, QColor(SURFACE))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(WINDOW_BG))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(SURFACE))
    palette.setColor(QPalette.ColorRole.Text, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Button, QColor(SURFACE))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.BrightText, QColor(SURFACE))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(SURFACE))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(TEXT_SECONDARY))
    palette.setColor(QPalette.ColorGroup.Disabled,
                     QPalette.ColorRole.Text, QColor(DISABLED_TEXT))
    palette.setColor(QPalette.ColorGroup.Disabled,
                     QPalette.ColorRole.ButtonText, QColor(DISABLED_TEXT))
    palette.setColor(QPalette.ColorGroup.Disabled,
                     QPalette.ColorRole.WindowText, QColor(DISABLED_TEXT))
    palette.setColor(QPalette.ColorGroup.Disabled,
                     QPalette.ColorRole.Base, QColor(DISABLED_BG))
    palette.setColor(QPalette.ColorGroup.Disabled,
                     QPalette.ColorRole.Button, QColor(DISABLED_BG))
    app.setPalette(palette)


def app_font():
    """Fuente base de la aplicación: Segoe UI 14 px normal."""
    from PySide6.QtGui import QFont

    font = QFont(FONT_FAMILY)
    font.setPointSize(10)          # ≈14 px a escala estándar
    font.setWeight(QFont.Weight.Normal)
    return font
