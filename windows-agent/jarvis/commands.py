"""
Contrato de comandos JARVIS (compartido por Android y Windows).

Los comandos se definen por `command_type` + `payload_json`, y se emiten
a través de Supabase (`device_commands`) cuando el LLM decide que la
acción es `remote` (target_device = el otro dispositivo).
"""

from __future__ import annotations

from typing import Any


# ---- Tipos de comando (command_type) ---------------------------------------

OPEN_URL = "OPEN_URL"        # {"url": "https://..."}
OPEN_APP = "OPEN_APP"        # {"app": "chrome"}
WRITE_TEXT = "WRITE_TEXT"    # {"text": "..."}
VOLUME = "VOLUME"            # {"action": "up|down|mute|set", "level": 0-100}
MEDIA_CONTROL = "MEDIA_CONTROL"  # {"action": "play|pause|next|prev"}
SYSTEM_POWER = "SYSTEM_POWER"    # {"action": "shutdown|restart|sleep|lock"}
NOTIFY = "NOTIFY"            # {"title": "...", "body": "..."}
OTHER = "OTHER"              # payload arbitrario

ALL_COMMAND_TYPES = [
    OPEN_URL, OPEN_APP, WRITE_TEXT, VOLUME, MEDIA_CONTROL, SYSTEM_POWER,
    NOTIFY, OTHER,
]


def payload_for(command_type: str, **fields: Any) -> dict[str, Any]:
    """Construye el payload_json de un comando."""
    return {"command_type": command_type, "payload": fields}


def is_remote_action(decision: dict[str, Any]) -> bool:
    """True si el LLM decidió enviar un comando al otro dispositivo."""
    return str(decision.get("decision", "")).lower() == "remote"
