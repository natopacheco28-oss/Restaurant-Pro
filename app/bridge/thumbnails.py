"""Proveedor de miniaturas para QML: `image://thumbs/...`.

Genera fotografías de productos nítidas y bien proporcionadas:

* **Recorte tipo `object-fit: cover`** — la imagen se escala para cubrir el
  área pedida y se recorta centrada (nunca se deforma ni se estira).
* **Esquinas redondeadas reales** dibujadas en la propia imagen, por lo que
  funcionan con cualquier backend de Qt Quick (incluido el de software,
  sin shaders ni máscaras).
* **Resolución física** — QML pide `sourceSize` = tamaño lógico × escala de
  Windows (125 %, 150 %, 200 %…), así la foto se ve nítida en pantallas HiDPI.
* **Caché LRU en memoria** por (ruta, fecha de modificación, tamaño, radio):
  re-dibujar listas no vuelve a leer ni a escalar el archivo.

Formato del id (lo arma `ProductThumbnail.qml`):
    image://thumbs/<w>x<h>r<radio>/<ruta codificada en URL>
donde w/h/radio están en píxeles LÓGICOS; el tamaño real lo da `requestedSize`.
"""
from __future__ import annotations

import os
import threading
from collections import OrderedDict
from typing import Optional
from urllib.parse import unquote

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath
from PySide6.QtQuick import QQuickImageProvider

CACHE_MAX = 400          # miniaturas en memoria (≈ 64×64×4 B → muy poco)
MAX_SIDE = 1024          # tope de seguridad por lado (px físicos)


def parse_thumb_id(thumb_id: str) -> tuple[int, int, float, str]:
    """`"48x48r8/data%2Fimgs%2Fa.png"` → (48, 48, 8.0, "data/imgs/a.png")."""
    spec, _, encoded = str(thumb_id or "").partition("/")
    width, height, radius = 64, 64, 0.0
    try:
        size_part, _, radius_part = spec.partition("r")
        w_txt, _, h_txt = size_part.partition("x")
        width = max(1, int(float(w_txt)))
        height = max(1, int(float(h_txt or w_txt)))
        radius = max(0.0, float(radius_part or 0))
    except (TypeError, ValueError):
        pass
    return width, height, radius, unquote(encoded)


def resolve_thumb_path(stored: str) -> Optional[str]:
    """Misma resolución que usa el resto de la app (portable, file://, abs)."""
    if not stored:
        return None
    try:
        from app.core.network.menu_sync import resolve_image

        path = resolve_image(stored)
    except Exception:
        path = None
    if path is None:
        return None
    return str(path) if os.path.isfile(str(path)) else None


def render_cover(source: QImage, out_w: int, out_h: int,
                 radius_px: float) -> QImage:
    """Escala `source` para CUBRIR out_w×out_h, recorta centrado y redondea."""
    out_w = max(1, min(int(out_w), MAX_SIDE))
    out_h = max(1, min(int(out_h), MAX_SIDE))
    result = QImage(out_w, out_h, QImage.Format.Format_ARGB32_Premultiplied)
    result.fill(Qt.GlobalColor.transparent)
    if source.isNull():
        return result
    scaled = source.scaled(out_w, out_h,
                           Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                           Qt.TransformationMode.SmoothTransformation)
    x = (scaled.width() - out_w) / 2.0
    y = (scaled.height() - out_h) / 2.0
    painter = QPainter(result)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        if radius_px > 0:
            path = QPainterPath()
            path.addRoundedRect(QRectF(0, 0, out_w, out_h), radius_px, radius_px)
            painter.setClipPath(path)
        painter.drawImage(QRectF(0, 0, out_w, out_h), scaled,
                          QRectF(x, y, out_w, out_h))
    finally:
        painter.end()
    return result


class ThumbnailProvider(QQuickImageProvider):
    """`image://thumbs/` — miniaturas recortadas, redondeadas y en caché."""

    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image,
                         QQuickImageProvider.Flag.ForceAsynchronousImageLoading)
        self._cache: "OrderedDict[tuple, QImage]" = OrderedDict()
        self._lock = threading.Lock()

    # --- caché ----------------------------------------------------------
    def _cache_get(self, key: tuple) -> Optional[QImage]:
        with self._lock:
            image = self._cache.get(key)
            if image is not None:
                self._cache.move_to_end(key)
            return image

    def _cache_put(self, key: tuple, image: QImage) -> None:
        with self._lock:
            self._cache[key] = image
            self._cache.move_to_end(key)
            while len(self._cache) > CACHE_MAX:
                self._cache.popitem(last=False)

    def cache_size(self) -> int:
        with self._lock:
            return len(self._cache)

    # --- API de Qt --------------------------------------------------------
    def requestImage(self, thumb_id: str, size: QSize,  # noqa: N802 (Qt)
                     requested_size: QSize) -> QImage:
        width, height, radius, stored = parse_thumb_id(thumb_id)
        out_w = requested_size.width() if requested_size.width() > 0 else width
        out_h = requested_size.height() if requested_size.height() > 0 else height
        # Mantener la proporción lógica pedida aunque solo llegue un lado
        if requested_size.width() > 0 and requested_size.height() <= 0:
            out_h = round(out_w * height / width)
        elif requested_size.height() > 0 and requested_size.width() <= 0:
            out_w = round(out_h * width / height)
        scale = out_w / float(width)
        radius_px = radius * scale

        path = resolve_thumb_path(stored)
        if path is None:
            image = QImage(1, 1, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(QColor(0, 0, 0, 0))
            if size is not None:
                size.setWidth(1)
                size.setHeight(1)
            return image
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            mtime = 0.0
        key = (path, mtime, out_w, out_h, round(radius_px, 2))
        image = self._cache_get(key)
        if image is None:
            image = render_cover(QImage(path), out_w, out_h, radius_px)
            self._cache_put(key, image)
        if size is not None:
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image
