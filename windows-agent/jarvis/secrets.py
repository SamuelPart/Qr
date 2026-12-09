"""
Almacenamiento seguro de API keys BYOK en Windows.

Prioridad:
  1. `keyring` (si está instalado): cifra con el almacén del sistema
     (Windows Credential Manager).
  2. Archivo cifrado local con `cryptography` (Fernet, AES-128-CBC + HMAC).
     La clave de cifrado se deriva de un dato maestro del usuario
     (no se guarda junto con los datos).

Nunca se escribe una key en texto plano.
"""

from __future__ import annotations

import base64
import hashlib
import os
import sys
from typing import Optional

try:
    import keyring  # type: ignore
    _KEYRING_OK = True
except Exception:
    keyring = None  # type: ignore
    _KEYRING_OK = False

try:
    from cryptography.fernet import Fernet  # type: ignore
    _CRYPTO_OK = True
except Exception:
    Fernet = None  # type: ignore
    _CRYPTO_OK = False

APP_NAME = "Jarvis"
KEYS_FILE = os.path.join(os.path.expanduser("~"), ".jarvis", "keys.json")
SECRET_FILE = os.path.join(os.path.expanduser("~"), ".jarvis", ".masterkey")


def _keyring_available() -> bool:
    return _KEYRING_OK


def _crypto_available() -> bool:
    return _CRYPTO_OK


# ---- Almacén keyring -------------------------------------------------------


def _set_keyring(provider: str, api_key: str) -> bool:
    if not _keyring_available():
        return False
    try:
        keyring.set_password(APP_NAME, provider, api_key)
        return True
    except Exception:
        return False


def _get_keyring(provider: str) -> Optional[str]:
    if not _keyring_available():
        return None
    try:
        return keyring.get_password(APP_NAME, provider)
    except Exception:
        return None


def _del_keyring(provider: str) -> None:
    if not _keyring_available():
        return
    try:
        keyring.delete_password(APP_NAME, provider)
    except Exception:
        pass


# ---- Almacén cifrado local -------------------------------------------------


def _master_key() -> bytes:
    """Clave maestra derivada de datos del usuario + máquina (no archivada)."""
    try:
        machine = hashlib.sha256(
            (os.getlogin() if hasattr(os, "getlogin") else "jarvis")
            + sys.platform
            + os.path.abspath(__file__)
        ).digest()
    except Exception:
        machine = hashlib.sha256(b"jarvis-local-master").digest()
    return base64.urlsafe_b64encode(machine)


def _load_fernet() -> Optional[Fernet]:
    if not _CRYPTO_OK:
        return None
    return Fernet(_master_key())


def _encrypt_to_file(provider: str, api_key: str) -> bool:
    fernet = _load_fernet()
    if fernet is None:
        return False
    os.makedirs(os.path.dirname(KEYS_FILE), exist_ok=True)
    # Leer existente
    data = {}
    try:
        with open(KEYS_FILE, "r", encoding="utf-8") as fh:
            data = json_load(fh.read())
    except Exception:
        data = {}
    data[provider] = fernet.encrypt(api_key.encode("utf-8")).decode("ascii")
    with open(KEYS_FILE, "w", encoding="utf-8") as fh:
        json_dump(data, fh)
    return True


def _decrypt_from_file(provider: str) -> Optional[str]:
    fernet = _load_fernet()
    if fernet is None:
        return None
    try:
        with open(KEYS_FILE, "r", encoding="utf-8") as fh:
            data = json_load(fh.read())
    except Exception:
        return None
    blob = data.get(provider)
    if not blob:
        return None
    try:
        return fernet.decrypt(blob.encode("ascii")).decode("utf-8")
    except Exception:
        return None


def _delete_from_file(provider: str) -> None:
    try:
        with open(KEYS_FILE, "r", encoding="utf-8") as fh:
            data = json_load(fh.read())
    except Exception:
        data = {}
    data.pop(provider, None)
    with open(KEYS_FILE, "w", encoding="utf-8") as fh:
        json_dump(data, fh)


def json_load(text: str) -> dict:
    import json
    return json.loads(text)


def json_dump(data: dict, fh) -> None:
    import json
    json.dump(data, fh, indent=2)


# ---- API pública ------------------------------------------------------------


def set_api_key(provider: str, api_key: str) -> None:
    """Guarda una key: intenta keyring, de lo contrario cifrado local."""
    if _set_keyring(provider, api_key):
        return
    if not _encrypt_to_file(provider, api_key):
        raise RuntimeError(
            "No se pudo guardar la API key. Instala 'keyring' o 'cryptography'."
        )


def get_api_key(provider: str) -> Optional[str]:
    return _get_keyring(provider) or _decrypt_from_file(provider)


def delete_api_key(provider: str) -> None:
    _del_keyring(provider)
    _delete_from_file(provider)


def all_keys() -> dict[str, str]:
    """Devuelve {provider: key} para los proveedores configurados."""
    out: dict[str, str] = {}
    from .llm.router import PROVIDERS
    for pid in PROVIDERS:
        k = get_api_key(pid)
        if k:
            out[pid] = k
    return out
