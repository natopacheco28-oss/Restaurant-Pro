"""Estilos centralizados de Restaurante Pro (tema claro único)."""
from app.ui.styles.theme import (
    ACCENT,
    ACCENT_HOVER,
    ACCENT_PRESSED,
    BORDER,
    DANGER,
    DEFAULT_ACCENT,
    DISABLED_BG,
    DISABLED_TEXT,
    FONT_FAMILY,
    SUCCESS,
    TEXT,
    TEXT_SECONDARY,
    TOPBAR,
    TOPBAR_TEXT,
    WARNING,
    WINDOW_BG,
    app_font,
    apply_light_palette,
    qcolor,
)

# Alias de compatibilidad con el historial del proyecto
COLOR_OK = SUCCESS
COLOR_WARN = WARNING
COLOR_ERROR = DANGER

__all__ = [
    "ACCENT", "ACCENT_HOVER", "ACCENT_PRESSED", "BORDER", "DANGER",
    "DEFAULT_ACCENT", "DISABLED_BG", "DISABLED_TEXT", "FONT_FAMILY",
    "SUCCESS", "TEXT", "TEXT_SECONDARY", "TOPBAR", "TOPBAR_TEXT",
    "WARNING", "WINDOW_BG", "app_font", "apply_light_palette", "qcolor",
    "COLOR_OK", "COLOR_WARN", "COLOR_ERROR",
]
