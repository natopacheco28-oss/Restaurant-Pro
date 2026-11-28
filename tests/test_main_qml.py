"""Pruebas del arranque QML congelado (PyInstaller).

Regresión del fallo «el .exe no abre»: QUrl(str) interpreta la letra de
unidad de Windows («C:») como esquema y la carga de MainWindow.qml fallaba
en silencio. Ahora se usa QUrl.fromLocalFile y todo error de arranque es
visible (diálogo + log).
"""
from __future__ import annotations

import sys
from pathlib import Path

import main_qml  # noqa: E402  (valida PROJECT_ROOT y sys.path al importar)


class TestQmlFrozenPaths:
    def test_qurl_windows_drive_letter(self, qapp):
        """QUrl(str) rompe rutas con letra de unidad; fromLocalFile no."""
        from PySide6.QtCore import QUrl

        win_path = r"C:\RestaurantePro\_internal\app\qml\pages\MainWindow.qml"
        broken = QUrl(win_path)
        assert broken.scheme() != "file"          # el bug histórico: 'c'
        fixed = QUrl.fromLocalFile(win_path)
        assert fixed.scheme() == "file"
        assert fixed.toLocalFile().endswith(win_path)

    def test_qml_dir_frozen_resolution(self, monkeypatch, tmp_path):
        """_qml_dir() usa sys._MEIPASS cuando está congelado."""
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
        assert main_qml._qml_dir() == tmp_path / "app" / "qml"

    def test_qml_dir_dev_resolution(self, monkeypatch):
        """_qml_dir() apunta al repositorio en desarrollo."""
        monkeypatch.setattr(main_qml.sys, "frozen", False, raising=False)
        assert main_qml._qml_dir() == main_qml.PROJECT_ROOT / "app" / "qml"
        assert (main_qml._qml_dir() / "pages" / "MainWindow.qml").exists()

    def test_qml_resources_present(self):
        """Los archivos QML que carga el entry point existen en el repo."""
        qml_dir = Path(main_qml.PROJECT_ROOT) / "app" / "qml"
        for name in ("Theme/Theme.qml", "Theme/qmldir",
                     "pages/MainWindow.qml", "components/AppButton.qml",
                     "components/DataTable.qml"):
            assert (qml_dir / name).exists(), name
