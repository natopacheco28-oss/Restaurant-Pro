"""Licencia local del software (SIN internet) con vinculación por HWID.

Modelo del desarrollador:
- La PC donde corre el software ES el equipo master; las APK Android solo
  funcionan conectadas a esta PC (red local de comandas), así que el
  software vale porque vive en la PC autorizada.
- El software se VINCULA automáticamente al hardware (HWID) de la PC donde
  se ejecuta por primera vez.
- El desarrollador entrega el software con su usuario maestro
  (nato / 1208). Dentro del programa, SOLO con la sesión del maestro,
  Ctrl+M abre la ventana para fijar el usuario/clave del negocio.
- Si alguien copia el programa a OTRA PC, el HWID no coincide → los datos
  de sesión del negocio SE BORRAN y las credenciales vuelven a ser las del
  desarrollador (nato / 1208): sin ellas no se puede entrar, y al entrar
  como maestro puede autorizar la nueva PC.

Todo se guarda en `data/license.json` (portable, junto al .exe). La clave
del negocio se guarda con hash PBKDF2 — jamás en claro. La del maestro
viene incrustada (hash con sal determinista, no reversible).

«Recordar usuario y clave»: tras un inicio de sesión correcto con la casilla
marcada se guarda un TOKEN aleatorio firmado (HMAC) con el hash de la clave
actual y el HWID. La clave NUNCA se guarda. El recuerdo deja de valer solo
si cambia la clave del negocio, si el programa se mueve a otra PC o si se
desmarca la casilla. El usuario maestro no se recuerda (abre Ctrl+M).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import platform
import secrets
import uuid
from pathlib import Path
from typing import Any, Optional

from app.core.security import verify_password

# ----------------------------------------------------------------------
# Usuario maestro del desarrollador (entrega de fábrica)
# ----------------------------------------------------------------------

MASTER_USER = "nato"

# PBKDF2 de la clave maestra con SAL DETERMINISTA (incrustada): permite
# verificar «1208» sin archivo y sin guardar la clave en claro.
_MASTER_SALT = b"RestaurantPro|master|v1|salt-fija-desarrollador"
_MASTER_ITERATIONS = 200_000


def _master_hash_for(password: bytes) -> str:
    """Hash PBKDF2 determinista (sal fija incrustada, no reversible).

    Mismo formato que security.verify_password: algo$iters$b64(sal)$b64(hash).
    """
    import base64

    digest = hashlib.pbkdf2_hmac(
        "sha256", password, _MASTER_SALT, _MASTER_ITERATIONS, dklen=32)
    return "$".join((
        "pbkdf2_sha256", str(_MASTER_ITERATIONS),
        base64.b64encode(_MASTER_SALT).decode("ascii"),
        base64.b64encode(digest).decode("ascii")))


MASTER_HASH = _master_hash_for(b"1208")


# ----------------------------------------------------------------------
# HWID: huella del hardware local (sin internet)
# ----------------------------------------------------------------------

def _windows_machine_guid() -> str:
    try:
        import winreg

        with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Cryptography") as key:
            value, _ = winreg.QueryValueEx(key, "MachineGuid")
            return str(value)
    except Exception:
        pass
    # fallbacks de Windows sin registro
    return "|".join(filter(None, (
        os.environ.get("COMPUTERNAME"),
        os.environ.get("PROCESSOR_IDENTIFIER"),
        os.environ.get("PROCESSOR_REVISION"),
        os.environ.get("SYSTEMROOT"),
    )))


def _unix_machine_id() -> str:
    for candidate in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        try:
            with open(candidate, encoding="ascii") as handle:
                text = handle.read().strip()
                if text:
                    return text
        except OSError:
            continue
    return ""


def current_hwid() -> str:
    """Huella SHA-256 de identificadores del hardware (estable por PC)."""
    if platform.system() == "Windows":
        base = _windows_machine_guid()
    else:
        base = _unix_machine_id() or platform.node()
    extras = "|".join((
        platform.system(), platform.machine(), str(uuid.getnode()),
    ))
    raw = f"{base}|{extras}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def hwid_short() -> str:
    """HWID legible (8 hex) para mostrar en Acerca de / soporte."""
    return current_hwid()[:8].upper()


# ----------------------------------------------------------------------
# Almacén de licencia portable (data/license.json)
# ----------------------------------------------------------------------

class LicenseStore:
    """Credenciales activas VINCULADAS al HWID de esta PC."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._data: dict[str, Any] = {}

    def load(self) -> dict[str, Any]:
        try:
            self._data = json.loads(
                self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            self._data = {}
        return self._data

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self._data, ensure_ascii=False, indent=2),
            encoding="utf-8")

    # -- estado ---------------------------------------------------------

    def is_valid_for(self, hwid: str) -> bool:
        """Vigente SOLO si el HWID coincide con el de la licencia."""
        return bool(self._data.get("hwid")) and self._data["hwid"] == hwid

    def username(self) -> str:
        return str(self._data.get("username") or "")

    def pass_hash(self) -> str:
        return str(self._data.get("pass_hash") or "")

    def is_master_license(self) -> bool:
        return bool(self._data.get("is_master"))

    # -- mutaciones -----------------------------------------------------

    def reset_to_master(self, hwid: str) -> None:
        """Credenciales de fábrica (desarrollador) para ESTA PC.

        Se usa al primer arranque y cuando el software se movió a otra PC:
        los datos de sesión del negocio se descartan.
        """
        self._data = {
            "hwid": hwid,
            "username": MASTER_USER,
            "pass_hash": MASTER_HASH,
            "is_master": True,
            "activated_at": _now(),
            "moved_from": self._data.get("hwid", "")
        }
        self.save()

    def set_business(self, username: str, pass_hash: str) -> None:
        """El desarrollador fija el usuario/clave del negocio (Ctrl+M)."""
        self._data["username"] = username
        self._data["pass_hash"] = pass_hash
        self._data["is_master"] = False
        self._data["business_set_at"] = _now()
        self._data.pop("remember", None)        # credenciales nuevas: olvidar
        self.save()

    # -- «Recordar usuario y clave» ---------------------------------------

    def remember_record(self) -> dict[str, Any]:
        rec = self._data.get("remember")
        return dict(rec) if isinstance(rec, dict) else {}

    def set_remember(self, record: dict[str, Any]) -> None:
        self._data["remember"] = dict(record)
        self.save()

    def clear_remember(self) -> None:
        if "remember" in self._data:
            self._data.pop("remember", None)
            self.save()


def _now() -> str:
    from datetime import datetime

    return datetime.now().isoformat(timespec="seconds")


# ----------------------------------------------------------------------
# Servicio de licencia (sesión activa)
# ----------------------------------------------------------------------

class LicensingService:
    """Verifica el acceso al software en cada arranque (local, sin red)."""

    def __init__(self, store: LicenseStore, hwid: Optional[str] = None) -> None:
        self.store = store
        self.hwid = hwid if hwid is not None else current_hwid()
        self._session_user: str = ""
        self._session_is_master: bool = False
        self.ensure()

    # -- arranque --------------------------------------------------------

    def ensure(self) -> dict:
        """Garantiza licencia válida para ESTA PC.

        - Primera vez o PC distinta (software movido) → se reinicia a las
          credenciales del desarrollador (nato/1208) y se pierden las del
          negocio que había en la PC anterior.
        """
        self.store.load()
        if not self.store.is_valid_for(self.hwid):
            self.store.reset_to_master(self.hwid)
        return {"username": self.store.username(),
                "is_master": self.store.is_master_license()}

    # -- sesión ----------------------------------------------------------

    def verify_login(self, username: str, password: str) -> dict:
        """Inicio de sesión local (comparación PBKDF2, sin internet)."""
        # Modo diagnóstico (CI/smoke en sandbox): NO usar en producción.
        if os.environ.get("RESTPRO_AUTOLOGIN") == "1":
            self._session_user = self.store.username()
            self._session_is_master = self.store.is_master_license()
            return {"ok": True, "is_master": self._session_is_master,
                    "message": "Autologin de diagnóstico."}
        username = str(username or "").strip()
        # El usuario MAESTRO del desarrollador puede entrar SIEMPRE, en
        # cualquier PC (soporte: cambiar credenciales del negocio).
        if username == MASTER_USER and verify_password(password, MASTER_HASH):
            self._session_user = username
            self._session_is_master = True
            return {"ok": True, "is_master": True,
                    "message": "Bienvenido."}
        ok = self.store.username() == username and verify_password(
            password, self.store.pass_hash())
        if not ok:
            return {"ok": False, "is_master": False,
                    "message": "Usuario o clave incorrectos."}
        self._session_user = username
        self._session_is_master = self.store.is_master_license()
        return {"ok": True,
                "is_master": self._session_is_master,
                "message": "Bienvenido."}

    # -- «Recordar usuario y clave» en esta PC ----------------------------

    MASTER_NOT_REMEMBERED = ("Por seguridad, el usuario maestro no se recuerda: "
                             "escribe la clave cada vez.")

    def _remember_sig(self, username: str, token: str) -> str:
        key = f"{self.store.pass_hash()}|{self.hwid}".encode("utf-8")
        msg = f"RestaurantPro|recordar|v1|{username}|{token}".encode("utf-8")
        return hmac.new(key, msg, hashlib.sha256).hexdigest()

    def remember_session(self) -> dict:
        """Recuerda al usuario de la sesión abierta (tras un login correcto)."""
        user = self._session_user
        if not user:
            return {"ok": False, "remembered": False, "message": "No hay sesión abierta."}
        if self._session_is_master or user == MASTER_USER \
                or self.store.is_master_license() or user != self.store.username():
            self.store.clear_remember()
            return {"ok": False, "remembered": False, "message": self.MASTER_NOT_REMEMBERED}
        token = secrets.token_hex(32)
        self.store.set_remember({"username": user, "token": token,
                                 "sig": self._remember_sig(user, token),
                                 "saved_at": _now()})
        return {"ok": True, "remembered": True,
                "message": "Usuario recordado en esta PC."}

    def forget_session(self) -> None:
        self.store.clear_remember()

    def remembered_user(self) -> str:
        """Usuario recordado y todavía válido (misma clave y misma PC), o «»."""
        rec = self.store.remember_record()
        if not rec:
            return ""
        user = str(rec.get("username") or "")
        token = str(rec.get("token") or "")
        sig = str(rec.get("sig") or "")
        valid = (bool(user) and bool(token) and user == self.store.username()
                 and user != MASTER_USER and not self.store.is_master_license()
                 and hmac.compare_digest(sig, self._remember_sig(user, token)))
        if not valid:
            self.store.clear_remember()          # clave cambiada / dato manipulado
            return ""
        return user

    def login_remembered(self) -> dict:
        """Entra con el usuario recordado (botón «Entrar» sin escribir la clave)."""
        user = self.remembered_user()
        if not user:
            return {"ok": False, "is_master": False,
                    "message": "El usuario recordado ya no es válido. Escribe usuario y clave."}
        self._session_user = user
        self._session_is_master = False
        return {"ok": True, "is_master": False, "message": "Bienvenido."}

    @property
    def session_user(self) -> str:
        return self._session_user

    @property
    def session_is_master(self) -> bool:
        return self._session_is_master

    def close_session(self) -> None:
        self._session_user = ""
        self._session_is_master = False

    # -- solo desarrollador ----------------------------------------------

    def set_business_credentials(self, username: str, password: str,
                                 confirm: str) -> dict:
        """Ctrl+M: SOLO la sesión maestra puede fijar las credenciales del
        negocio que usarán las PCs del cliente."""
        if not self._session_is_master:
            return {"ok": False,
                    "message": "Solo el usuario maestro puede hacerlo."}
        username = str(username or "").strip()
        if len(username) < 3:
            return {"ok": False,
                    "message": "El usuario debe tener al menos 3 caracteres."}
        if len(str(password)) < 4:
            return {"ok": False,
                    "message": "La clave debe tener al menos 4 caracteres."}
        if password != confirm:
            return {"ok": False,
                    "message": "Las claves no coinciden."}
        from app.core.security import hash_password

        self.store.set_business(username, hash_password(password))
        # La sesión sigue abierta como maestro en esta PC
        return {"ok": True,
                "message": f"Credenciales del negocio actualizadas "
                           f"(usuario «{username}») para esta PC."}
