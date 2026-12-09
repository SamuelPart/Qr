"""Almacenamiento seguro local de la configuración (BYOK + Supabase Auth).

- Las API keys y la contraseña de Supabase se guardan en el *keyring* del
  sistema (Administrador de credenciales en Windows).
- Si keyring no está disponible, se usa un archivo cifrado con Fernet.
- El resto de la configuración va en config.json (ignorado por git).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
from pathlib import Path

SERVICE = "jarvis-windows-agent"
SECRET_NAMES = ("groq", "gemini", "openrouter", "cerebras", "mistral", "supabase_password")

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
EXAMPLE_PATH = BASE_DIR / "config.example.json"
SECRETS_PATH = BASE_DIR / ".jarvis_secrets.enc"


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        if EXAMPLE_PATH.exists():
            CONFIG_PATH.write_text(EXAMPLE_PATH.read_text(encoding="utf-8"), encoding="utf-8")
        else:
            CONFIG_PATH.write_text("{}", encoding="utf-8")
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def save_config(cfg: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def is_configured(cfg: dict) -> bool:
    url = (cfg.get("supabase_url") or "").strip()
    email = (cfg.get("supabase_email") or "").strip()
    return bool(url) and "TU-PROYECTO" not in url and bool(email)


# --- secretos ---------------------------------------------------------------
def _machine_key() -> bytes:
    raw = f"{platform.node()}|{platform.system()}|{os.environ.get('USERNAME', 'jarvis')}"
    return base64.urlsafe_b64encode(hashlib.sha256(raw.encode()).digest())


def save_secrets(values: dict[str, str]) -> None:
    try:
        import keyring
        for name, value in values.items():
            if value:
                keyring.set_password(SERVICE, name, value)
        return
    except Exception:
        pass

    from cryptography.fernet import Fernet
    existing = _load_fernet_secrets()
    existing.update({k: v for k, v in values.items() if v})
    token = Fernet(_machine_key()).encrypt(json.dumps(existing).encode())
    SECRETS_PATH.write_bytes(token)


def _load_fernet_secrets() -> dict[str, str]:
    if not SECRETS_PATH.exists():
        return {}
    try:
        from cryptography.fernet import Fernet
        data = Fernet(_machine_key()).decrypt(SECRETS_PATH.read_bytes())
        return json.loads(data.decode())
    except Exception:
        return {}


def load_secrets() -> dict[str, str]:
    try:
        import keyring
        out = {}
        for name in SECRET_NAMES:
            value = keyring.get_password(SERVICE, name)
            if value:
                out[name] = value
        if out:
            return out
    except Exception:
        pass
    return _load_fernet_secrets()


def get_secret(name: str) -> str:
    return load_secrets().get(name, "")


def save_api_keys(keys: dict[str, str]) -> None:
    save_secrets(keys)


def load_api_keys() -> dict[str, str]:
    secrets = load_secrets()
    return {n: secrets.get(n, "") for n in ("groq", "gemini", "openrouter", "cerebras", "mistral")}


# --- proveedores ------------------------------------------------------------
def providers_from_config(cfg: dict) -> list:
    from llm_router import Provider

    stored = load_api_keys()
    providers = []
    for item in cfg.get("providers", []):
        name = item.get("name", "")
        key = stored.get(name) or item.get("api_key", "")
        providers.append(Provider(
            name=name,
            api_key=key,
            model=item.get("model", ""),
            enabled=bool(item.get("enabled", True)),
        ))
    return providers
