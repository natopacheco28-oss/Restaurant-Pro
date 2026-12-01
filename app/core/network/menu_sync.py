"""Menú para la APK: productos, categorías y MINIATURAS de fotos.

La PC es la fuente de la verdad del menú. Contratos que se sirven aquí:

APK «Restaurant Pro Móvil 1.1» (respuestas ≤ 64 KiB, timeout 10 s):
- `menu` → cada producto trae `image_available` (true SOLO si hay una
  miniatura utilizable).
- `product_image` → `{"ok", "product_id", "image_base64"}`: JPEG ≤ 512 px y
  ≤ 56 000 caracteres Base64 (sin prefijo data:, sin saltos de línea).

Protocolo v2 (docs/PROTOCOLO_APK.md): además `menu_version`, `image_id`,
`sync`, `image` e `images`, con los mismos límites de tamaño.

Las miniaturas se generan con Pillow a partir de la foto del producto y se
cachean en disco (`data/thumbs/`) por huella del archivo. La primera
generación se hace en un hilo de fondo al pedir el menú, para que `menu`
responda rápido aunque haya muchas fotos nuevas.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import shutil
import threading
from io import BytesIO
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

# Límites del protocolo de la APK 1.1
APK_MAX_RESPONSE = 64 * 1024           # bytes por respuesta (incluye "\n")
APK_MAX_B64 = 56_000                   # caracteres Base64 por miniatura
APK_THUMB_SIDE = 512                   # lado máximo recomendado
# Protección contra archivos enormes o «bombas» de descompresión
MAX_SOURCE_BYTES = 40 * 1024 * 1024
MAX_SOURCE_PIXELS = 60_000_000         # p. ej. 9000 × 6600

DEFAULT_THUMB = 256                    # tamaño por defecto del protocolo v2
MIN_THUMB = 64
MAX_THUMB = APK_THUMB_SIDE
MAX_BATCH = 30                         # miniaturas por petición `images`
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif"}
SOURCE_FORMATS = {"JPEG", "PNG", "WEBP", "BMP", "GIF", "MPO"}

# Escalones para encajar la miniatura en el límite de Base64
_SIDES = (512, 448, 384, 320, 256, 224, 192, 160, 128, 96, 64)
_QUALITIES = (82, 72, 62, 52, 42)

UNAVAILABLE = {"ok": False, "message": "Imagen no disponible."}


# ----------------------------------------------------------------------
# Rutas de imagen
# ----------------------------------------------------------------------

def resolve_image(stored: Optional[str]) -> Optional[Path]:
    """Ruta real del archivo de imagen guardado en el producto.

    Acepta los formatos que puede haber guardado la PC:
    - URL de QML (`file:///C:/fotos/taco.png`) — productos antiguos
    - ruta absoluta (`C:\\fotos\\taco.png`)
    - ruta portable relativa a la carpeta del programa (`data/imgs/x.png`)
    Devuelve None si no hay imagen o el archivo ya no existe.
    """
    text = str(stored or "").strip()
    if not text:
        return None
    if text.lower().startswith("file:"):
        parsed = urlparse(text)
        raw = parsed.path or ""
        if parsed.netloc and parsed.netloc not in ("", "localhost"):
            raw = f"//{parsed.netloc}{raw}"          # ruta UNC de red
        # url2pathname (Windows) ya decodifica los %XX; en POSIX, unquote.
        path = Path(url2pathname(raw)) if os.name == "nt" else Path(unquote(raw))
    else:
        path = Path(text)
        if not path.is_absolute():
            try:
                from app.core.paths import resolve_portable

                path = resolve_portable(text)
            except Exception:
                pass
    try:
        if path.is_file() and path.suffix.lower() in IMAGE_EXTS:
            return path
    except OSError:
        return None
    return None


def image_id_for(path: Optional[Path]) -> str:
    """Huella estable de la imagen (cambia si el archivo cambia)."""
    if path is None:
        return ""
    try:
        st = path.stat()
    except OSError:
        return ""
    raw = f"{path.resolve()}|{st.st_size}|{st.st_mtime_ns}".encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:16]


def clamp_size(size: Any) -> int:
    try:
        value = int(size or DEFAULT_THUMB)
    except (TypeError, ValueError):
        value = DEFAULT_THUMB
    return max(MIN_THUMB, min(MAX_THUMB, value))


def b64_len(n_bytes: int) -> int:
    """Caracteres Base64 (estándar, con relleno) para n bytes."""
    return 4 * math.ceil(n_bytes / 3)


def source_ok(path: Optional[Path]) -> bool:
    """Valida la foto original SIN decodificarla (solo encabezado)."""
    if path is None:
        return False
    try:
        if path.stat().st_size > MAX_SOURCE_BYTES:
            return False
        from PIL import Image

        with Image.open(path) as img:
            width, height = img.size
            return (str(img.format or "").upper() in SOURCE_FORMATS
                    and width > 0 and height > 0
                    and width * height <= MAX_SOURCE_PIXELS)
    except Exception:
        return False


def fitted_jpeg(path: Path, max_side: int = APK_THUMB_SIDE,
                max_b64: int = APK_MAX_B64) -> Optional[bytes]:
    """JPEG de la foto ajustado a `max_side` px y a `max_b64` caracteres.

    Reduce calidad y luego tamaño hasta que quepa. None si la foto no es
    válida o no se puede generar dentro de los límites.
    """
    if not source_ok(path):
        return None
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return None
    try:
        with Image.open(path) as img:
            if img.format == "JPEG":
                img.draft("RGB", (max_side * 2, max_side * 2))
            img = ImageOps.exif_transpose(img)
            if img.mode in ("RGBA", "LA", "P", "PA"):
                img = img.convert("RGBA")
                background = Image.new("RGB", img.size, (255, 255, 255))
                background.paste(img, mask=img.split()[-1])
                img = background
            else:
                img = img.convert("RGB")
            img.load()
            base = img
    except Exception:
        return None
    sides = [s for s in _SIDES if s <= max_side] or [max_side]
    if max_side not in sides and max_side < _SIDES[0]:
        sides.insert(0, max_side)
    for side in sides:
        candidate = base.copy()
        candidate.thumbnail((side, side), Image.LANCZOS)
        for quality in _QUALITIES:
            buffer = BytesIO()
            candidate.save(buffer, "JPEG", quality=quality, optimize=True)
            data = buffer.getvalue()
            if b64_len(len(data)) <= max_b64:
                return data
    return None


# ----------------------------------------------------------------------
# Fotos de productos (administración en la PC)
# ----------------------------------------------------------------------

def store_product_image(source: str, dest_dir: Optional[Path] = None) -> str:
    """Copia la foto elegida a `data/imgs/productos/` y devuelve la ruta a
    guardar en el producto (portable si queda dentro de la carpeta del
    programa).

    Así la foto no se pierde si el archivo original se mueve, y la PC puede
    generar miniaturas para la APK. Si `source` está vacío devuelve "". Si
    no se puede resolver (p. ej. un producto antiguo cuya foto ya no
    existe) se devuelve tal cual para no impedir guardar el producto.
    """
    text = str(source or "").strip()
    if not text:
        return ""
    path = resolve_image(text)
    if path is None:
        return text
    try:
        from app.core.paths import app_base_dir, images_dir
    except Exception:  # pragma: no cover - entorno sin paths
        app_base_dir = None
        images_dir = None
    if dest_dir is None:
        dest_dir = images_dir() / "productos"
    dest_dir = Path(dest_dir)
    try:
        if path.resolve().parent == dest_dir.resolve():
            return _portable(path, app_base_dir)
    except OSError:
        pass
    if not source_ok(path):
        raise ValueError("Formato de imagen no soportado o archivo demasiado "
                         "grande (usa JPG, PNG o WEBP).")
    digest = hashlib.sha1(path.read_bytes()).hexdigest()[:16]
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"producto_{digest}{path.suffix.lower()}"
    if not dest.exists():
        shutil.copyfile(path, dest)
    return _portable(dest, app_base_dir)


def _portable(path: Path, app_base_dir: Optional[Callable[[], Path]]) -> str:
    if app_base_dir is not None:
        try:
            return path.resolve().relative_to(
                Path(app_base_dir()).resolve()).as_posix()
        except (ValueError, OSError):
            pass
    return str(path)


# ----------------------------------------------------------------------
# Servicio de menú + miniaturas
# ----------------------------------------------------------------------

class MenuSync:
    """Construye el menú versionado y sirve miniaturas para la APK."""

    def __init__(self, db: Any,
                 thumbs_dir: Optional[Callable[[], Path] | Path] = None,
                 background: bool = True) -> None:
        self.db = db
        self._thumbs_dir = thumbs_dir
        self._background = background
        self._lock = threading.Lock()
        self._header_ok: dict[str, bool] = {}     # image_id → foto válida
        self._failed: set[str] = set()            # image_id sin miniatura
        self._pending: dict[str, Path] = {}       # cola de generación
        self._worker: Optional[threading.Thread] = None

    # -- caché de miniaturas -------------------------------------------

    def thumbs_dir(self) -> Path:
        if self._thumbs_dir is None:
            from app.core.paths import data_dir

            return data_dir() / "thumbs"
        if callable(self._thumbs_dir):
            return Path(self._thumbs_dir())
        return Path(self._thumbs_dir)

    def _cache_file(self, image_id: str, side: int) -> Path:
        return self.thumbs_dir() / f"{image_id}_{int(side)}.jpg"

    def thumbnail(self, path: Optional[Path],
                  side: int = APK_THUMB_SIDE) -> Optional[bytes]:
        """Miniatura JPEG (cacheada) dentro de los límites de la APK."""
        image_id = image_id_for(path)
        if not image_id:
            return None
        cache = self._cache_file(image_id, side)
        try:
            if cache.is_file():
                data = cache.read_bytes()
                if data and b64_len(len(data)) <= APK_MAX_B64:
                    return data
        except OSError:
            pass
        if image_id in self._failed:
            return None
        data = fitted_jpeg(path, max_side=side)
        if data is None:
            with self._lock:
                self._failed.add(image_id)
            return None
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache.with_suffix(f".{threading.get_ident()}.tmp")
            tmp.write_bytes(data)
            tmp.replace(cache)
        except OSError:
            pass
        return data

    def image_available(self, path: Optional[Path]) -> bool:
        """True SOLO si hay (o puede generarse) una miniatura utilizable."""
        image_id = image_id_for(path)
        if not image_id or image_id in self._failed:
            return False
        if self._cache_file(image_id, APK_THUMB_SIDE).is_file():
            return True
        ok = self._header_ok.get(image_id)
        if ok is None:
            ok = source_ok(path)
            with self._lock:
                self._header_ok[image_id] = ok
        if not ok:
            with self._lock:
                self._failed.add(image_id)
            return False
        self._schedule(image_id, path)
        return True

    def _schedule(self, image_id: str, path: Path) -> None:
        """Genera la miniatura en segundo plano (o al momento sin hilos)."""
        if not self._background:
            self.thumbnail(path)
            return
        with self._lock:
            self._pending[image_id] = path
            if self._worker is not None and self._worker.is_alive():
                return
            self._worker = threading.Thread(
                target=self._drain, name="MenuThumbs", daemon=True)
            self._worker.start()

    def _drain(self) -> None:
        while True:
            with self._lock:
                if not self._pending:
                    self._worker = None
                    return
                _, path = self._pending.popitem()
            try:
                self.thumbnail(path)
            except Exception:
                pass

    def wait_idle(self, timeout: float = 10.0) -> None:
        """Espera a que termine la generación en fondo (pruebas)."""
        worker = self._worker
        if worker is not None:
            worker.join(timeout)

    # -- menú ----------------------------------------------------------

    def _rows(self) -> tuple[list[dict], list[dict]]:
        products = self.db.query(
            """
            SELECT p.id, p.name, p.price, p.image, p.category_id,
                   c.name AS category_name
              FROM products p
              LEFT JOIN categories c ON c.id = p.category_id
             WHERE p.available = 1
             ORDER BY p.name COLLATE NOCASE
            """)
        categories = self.db.query(
            "SELECT id, name, sort FROM categories "
            "ORDER BY sort, name COLLATE NOCASE")
        return [dict(r) for r in products], [dict(r) for r in categories]

    def build_menu(self) -> dict:
        """Menú visible en la APK + `menu_version` (huella del contenido).

        Campos por producto: id, name, price, category (compatibles con la
        APK original) + image_available (APK 1.1) + category_id e image_id
        (protocolo v2; image_id vacío si no hay miniatura).
        """
        rows, cats = self._rows()
        products = []
        for row in rows:
            path = resolve_image(row.get("image"))
            available = self.image_available(path)
            products.append({
                "id": int(row["id"]),
                "name": str(row["name"]),
                "price": float(row["price"] or 0),
                "category": str(row.get("category_name") or ""),
                "category_id": int(row["category_id"] or 0),
                "image_available": available,
                "image_id": image_id_for(path) if available else "",
            })
        categories = [{"id": int(c["id"]), "name": str(c["name"]),
                       "sort": int(c["sort"] or 0)} for c in cats]
        fingerprint = json.dumps({"p": products, "c": categories},
                                 sort_keys=True, ensure_ascii=False)
        version = hashlib.sha1(fingerprint.encode("utf-8")).hexdigest()[:16]
        return {"menu_version": version, "products": products,
                "categories": categories, "count": len(products)}

    def menu_version(self) -> str:
        return self.build_menu()["menu_version"]

    # -- miniaturas para la red ---------------------------------------

    def _product_image(self, product_id: int) -> Optional[Path]:
        row = self.db.one("SELECT image FROM products WHERE id = ?",
                          (int(product_id),))
        return resolve_image(row["image"]) if row else None

    def product_image_payload(self, product_id: Any) -> dict:
        """APK 1.1: {"ok", "product_id", "image_base64"} o UNAVAILABLE."""
        try:
            pid = int(product_id)
        except (TypeError, ValueError):
            return dict(UNAVAILABLE)
        if pid <= 0:
            return dict(UNAVAILABLE)
        try:
            data = self.thumbnail(self._product_image(pid), APK_THUMB_SIDE)
        except Exception:
            data = None
        if not data:
            return dict(UNAVAILABLE)
        encoded = base64.b64encode(data).decode("ascii")
        if len(encoded) > APK_MAX_B64:
            return dict(UNAVAILABLE)
        return {"ok": True, "product_id": pid, "image_base64": encoded}

    def image_payload(self, product_id: int, size: Any = DEFAULT_THUMB) -> dict:
        """Protocolo v2 (`image`): miniatura de `size` px en base64."""
        side = clamp_size(size)
        path = self._product_image(int(product_id))
        data = self.thumbnail(path, side) if path is not None else None
        if not data:
            return {"ok": False, "product_id": int(product_id),
                    "message": "Imagen no disponible."}
        return {"ok": True, "product_id": int(product_id),
                "image_id": image_id_for(path), "mime": "image/jpeg",
                "size": side, "data": base64.b64encode(data).decode("ascii")}

    def images_payload(self, product_ids: list, size: Any = DEFAULT_THUMB,
                       budget: int = APK_MAX_RESPONSE - 2048) -> dict:
        """Protocolo v2 (`images`): varias miniaturas sin pasar de 64 KiB.

        Las que no caben en esta respuesta se listan en `deferred` para
        pedirlas en otra petición.
        """
        ids: list[int] = []
        for raw in list(product_ids or [])[:MAX_BATCH]:
            try:
                ids.append(int(raw))
            except (TypeError, ValueError):
                continue
        images, missing, deferred = [], [], []
        used = 0
        for pid in ids:
            if used >= budget:
                deferred.append(pid)
                continue
            item = self.image_payload(pid, size)
            if not item.get("ok"):
                missing.append(pid)
                continue
            cost = len(json.dumps(item)) + 2
            if used + cost > budget:
                deferred.append(pid)
                continue
            used += cost
            images.append(item)
        return {"ok": True, "images": images, "missing": missing,
                "deferred": deferred, "max_batch": MAX_BATCH}
