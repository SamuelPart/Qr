"""
Acciones locales que el agente Windows puede ejecutar al recibir un comando.

Contrato: `execute_command(command_type, payload) -> str` (mensaje de confirmación).

Implementa:
  OPEN_URL      -> abrir URL en el navegador
  OPEN_APP      -> abrir una aplicación (chrome, notepad, etc.)
  WRITE_TEXT    -> escribir texto en la pantalla (pyautogui)
  VOLUME        -> subir/bajar/silenciar volumen (psutil/mixer)
  MEDIA_CONTROL -> play/pause/next/prev (teclas multimedia)
  SYSTEM_POWER  -> apagar/reiniciar/dormir/bloquear PC
  NOTIFY        -> notificación del sistema
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from typing import Any

logger = logging.getLogger("jarvis.actions")


def execute_command(command_type: str, payload: dict[str, Any]) -> str:
    try:
        if command_type == "OPEN_URL":
            return _open_url(payload)
        if command_type == "OPEN_APP":
            return _open_app(payload)
        if command_type == "WRITE_TEXT":
            return _write_text(payload)
        if command_type == "VOLUME":
            return _volume(payload)
        if command_type == "MEDIA_CONTROL":
            return _media(payload)
        if command_type == "SYSTEM_POWER":
            return _power(payload)
        if command_type == "NOTIFY":
            return _notify(payload)
        return f"Comando no soportado: {command_type}"
    except Exception as exc:  # noqa: BLE001
        logger.error("Error en execute_command: %s", exc)
        return f"Error: {exc}"


def _open_url(payload: dict[str, Any]) -> str:
    url = payload.get("url", "")
    if not url:
        return "Error: no hay 'url' en el payload"
    os.startfile(url)  # type: ignore[attr-defined]
    return f"Abriendo {url}"


def _open_app(payload: dict[str, Any]) -> str:
    app = payload.get("app", "")
    if not app:
        return "Error: no hay 'app' en el payload"
    # Intentar con comando de Windows
    try:
        subprocess.Popen([app], shell=True)
    except FileNotFoundError:
        # Intentar abrir por nombre de executable común
        subprocess.Popen(["explorer", app], shell=True)
    return f"Abriendo {app}"


def _write_text(payload: dict[str, Any]) -> str:
    text = payload.get("text", "")
    if not text:
        return "Error: no hay 'text' en el payload"
    import pyautogui
    pyautogui.write(text)
    return f"Escribiendo: {text[:60]}"


def _volume(payload: dict[str, Any]) -> str:
    action = payload.get("action", "up")
    level = payload.get("level")
    # Windows: usar nircmd o pyvol (si está disponible). Si no, informar.
    try:
        from pyvol import PyVol  # type: ignore
        vol = PyVol()
        if action == "mute":
            vol.mute()
        elif action == "set" and level is not None:
            vol.set_volume(int(level))
        else:
            if action == "up":
                vol.volume_up()
            elif action == "down":
                vol.volume_down()
        return f"Volumen: {action}"
    except Exception:
        return f"Volumen: {action} (control no disponible sin pyvol)"


def _media(payload: dict[str, Any]) -> str:
    action = payload.get("action", "play")
    import pyautogui
    mapping = {
        "play": "mediaplaypause",
        "pause": "mediaplaypause",
        "next": "medianexttrack",
        "prev": "mediaprevtrack",
    }
    key = mapping.get(action)
    if key:
        pyautogui.press(key)
    return f"Multimedia: {action}"


def _power(payload: dict[str, Any]) -> str:
    action = payload.get("action", "shutdown")
    if action == "shutdown":
        subprocess.run(["shutdown", "/s", "/t", "0"], check=True)
    elif action == "restart":
        subprocess.run(["shutdown", "/r", "/t", "0"], check=True)
    elif action == "sleep":
        subprocess.run(["rundll32", "powrprof.dll,SetSuspendState 0,1,0"], check=True)
    elif action == "lock":
        subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"], check=True)
    else:
        return f"Acción de potencia no soportada: {action}"
    return f"Power: {action}"


def _notify(payload: dict[str, Any]) -> str:
    title = payload.get("title", "JARVIS")
    body = payload.get("body", "")
    try:
        from win10toast_notif import ToastNotifier  # type: ignore
        ToastNotifier().show_toast(title, body)
    except Exception:
        logger.info("Notificación: %s — %s", title, body)
    return f"Notificada: {title}"
