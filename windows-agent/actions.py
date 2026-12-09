"""Acciones locales de Windows ejecutadas por JARVIS.

SEGURIDAD: SHUTDOWN / RESTART solo se ejecutan con payload["confirm"] == true.
Sin confirmación, el agente pide confirmación y NO apaga nada.
"""
from __future__ import annotations

import logging
import os
import subprocess
import webbrowser

log = logging.getLogger("jarvis.actions")

KNOWN_APPS = {
    "chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "edge": "msedge.exe",
    "notepad": "notepad.exe",
    "calculadora": "calc.exe",
    "calc": "calc.exe",
    "paint": "mspaint.exe",
    "spotify": "spotify.exe",
    "discord": "Discord.exe",
    "vscode": "code.cmd",
    "codigo": "code.cmd",
    "explorador": "explorer.exe",
    "word": "winword.exe",
    "excel": "excel.exe",
}


def open_url(url: str) -> str:
    if not url:
        return "No me diste una dirección web."
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    webbrowser.open(url)
    return f"Abriendo {url}"


def open_app(name: str) -> str:
    if not name:
        return "No me dijiste qué aplicación abrir."
    target = KNOWN_APPS.get(name.strip().lower(), name)
    try:
        if os.path.isabs(target) and os.path.exists(target):
            os.startfile(target)  # noqa: S606
        else:
            subprocess.Popen([target], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, shell=False)  # noqa: S603
        return f"Abriendo {name}."
    except Exception as e:
        return f"No pude abrir {name}: {e}"


def type_text(text: str) -> str:
    if not text:
        return "No hay texto que escribir."
    import pyautogui
    pyautogui.write(text, interval=0.01)
    return "Texto escrito."


def set_volume(level: int) -> str:
    level = max(0, min(100, int(level)))
    try:
        from pycaw.pycaw import AudioUtilities
        device = AudioUtilities.GetSpeakers()
        device.EndpointVolume.SetMasterVolumeLevelScalar(level / 100, None)
        return f"Volumen al {level} por ciento."
    except Exception as e:
        log.debug("pycaw falló (%s); usando teclas multimedia.", e)

    # Respaldo: subir/bajar 2 puntos por pulsación (cada pulsación = 2%).
    import pyautogui
    for _ in range(abs(level - 50) // 2):
        pyautogui.press("volumeup" if level > 50 else "volumedown")
    return f"Ajustando el volumen hacia el {level} por ciento."


def media_control(action: str) -> str:
    import pyautogui
    keys = {
        "play": "playpause", "pause": "playpause", "stop": "stop",
        "next": "nexttrack", "previous": "prevtrack",
        "mute": "volumemute", "unmute": "volumemute",
    }
    key = keys.get(action.lower())
    if not key:
        return f"Acción multimedia desconocida: {action}"
    pyautogui.press(key)
    return f"Multimedia: {action}."


def lock_pc() -> str:
    subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"], capture_output=True)
    return "Bloqueando la computadora."


def shutdown(confirm: bool) -> str:
    if not confirm:
        return ("Necesito tu confirmación para apagar la computadora. "
                "Di 'sí, apaga' para confirmar.")
    subprocess.Popen(["shutdown", "/s", "/t", "5"])  # noqa: S603
    return "Apagando la computadora en 5 segundos."


def restart(confirm: bool) -> str:
    if not confirm:
        return ("Necesito tu confirmación para reiniciar. "
                "Di 'sí, reinicia' para confirmar.")
    subprocess.Popen(["shutdown", "/r", "/t", "5"])  # noqa: S603
    return "Reiniciando en 5 segundos."


def system_status() -> str:
    import psutil
    cpu = psutil.cpu_percent(interval=0.5)
    mem = psutil.virtual_memory().percent
    battery = psutil.sensors_battery()
    parts = [f"CPU al {cpu:.0f} por ciento", f"memoria al {mem:.0f} por ciento"]
    if battery is not None:
        charging = " (cargando)" if battery.power_plugged else ""
        parts.append(f"batería al {int(battery.percent)} por ciento{charging}")
    return ", ".join(parts) + "."


def execute(command_type: str, payload: dict) -> str:
    """Ejecuta una orden y devuelve el texto de respuesta (TTS + Supabase)."""
    payload = payload or {}
    try:
        match command_type.upper():
            case "OPEN_URL":
                return open_url(str(payload.get("url", "")))
            case "OPEN_APP":
                return open_app(str(payload.get("app") or payload.get("name") or ""))
            case "TYPE_TEXT":
                return type_text(str(payload.get("text", "")))
            case "SET_VOLUME":
                return set_volume(payload.get("level", 50))
            case "MEDIA_CONTROL":
                return media_control(str(payload.get("action", "play")))
            case "LOCK":
                return lock_pc()
            case "SHUTDOWN":
                return shutdown(bool(payload.get("confirm")))
            case "RESTART":
                return restart(bool(payload.get("confirm")))
            case "SYSTEM_STATUS":
                return system_status()
            case "CHAT":
                return str(payload.get("text", "Estoy aquí."))
            case _:
                return f"Orden no soportada en Windows: {command_type}"
    except Exception as e:
        log.exception("Error ejecutando %s", command_type)
        return f"Error ejecutando {command_type}: {e}"
