"""
Configuración del agente JARVIS Windows.

Se carga de `.env` (python-dotenv) o variables de entorno:
  SUPABASE_URL=https://xxx.supabase.co
  SUPABASE_ANON_KEY=eyJhbGci...
  JARVIS_DEVICE_ID=          (token único del dispositivo, generado al primer arranque)
  JARVIS_DEVICE_NAME=Mi PC
  JARVIS_DEVICE_PLATFORM=WINDOWS
"""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass


@dataclass
class AppConfig:
    supabase_url: str = ""
    supabase_anon_key: str = ""
    device_id: str = ""
    device_name: str = "Mi PC"
    device_platform: str = "WINDOWS"

    @classmethod
    def from_env(cls) -> "AppConfig":
        device_id = os.getenv("JARVIS_DEVICE_ID", "")
        if not device_id:
            # Genera un token único y persistente en ~/.jarvis/device_id
            device_id = _persisted_device_id()
        return cls(
            supabase_url=os.getenv("SUPABASE_URL", ""),
            supabase_anon_key=os.getenv("SUPABASE_ANON_KEY", ""),
            device_id=device_id,
            device_name=os.getenv("JARVIS_DEVICE_NAME", "Mi PC"),
            device_platform=os.getenv("JARVIS_DEVICE_PLATFORM", "WINDOWS"),
        )


def _persisted_device_id() -> str:
    import os
    path = os.path.join(os.path.expanduser("~"), ".jarvis", "device_id")
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as fh:
                return fh.read().strip()
        new_id = str(uuid.uuid4())
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(new_id)
        return new_id
    except OSError:
        return str(uuid.uuid4())
