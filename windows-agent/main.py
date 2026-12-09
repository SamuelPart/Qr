"""JARVIS Windows Agent — entrada principal.

- Bandeja del sistema (o consola con --headless).
- Inicia sesión en Supabase Auth y escucha `device_commands` (Android -> PC).
- Escucha local por micrófono o texto y enruta con el router BYOK.
- Ejecuta acciones locales y responde por voz (edge-tts).

Uso:
    python main.py              # bandeja del sistema
    python main.py --headless   # consola (sin bandeja)
    python main.py --login      # solo guardar credenciales y salir
"""
from __future__ import annotations

import argparse
import logging
import threading
import time

import actions
import config_store
from llm_router import AllProvidersFailed, LlmRouter
from supabase_client import AuthError, SupabaseClient
from voice import listen, speak

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("jarvis.main")

CFG = config_store.load_config()
ROUTER = LlmRouter(config_store.providers_from_config(CFG))
TTS_VOICE = CFG.get("tts_voice", "es-ES-AlvaroNeural")

SUPABASE: SupabaseClient | None = None


def _build_supabase() -> SupabaseClient | None:
    if not config_store.is_configured(CFG):
        return None
    return SupabaseClient(
        url=CFG.get("supabase_url", ""),
        anon_key=CFG.get("supabase_anon_key", ""),
        email=CFG.get("supabase_email", ""),
        password=config_store.get_secret("supabase_password"),
    )


def say(text: str) -> None:
    if text:
        log.info("JARVIS: %s", text)
        speak(text, TTS_VOICE)


# --- flujo local -------------------------------------------------------------
def handle_text(text: str) -> None:
    """Orden local (voz/texto) -> LLM -> acción local o remota."""
    log.info("Orden local: %s", text)
    try:
        decision = ROUTER.route(text)
    except AllProvidersFailed as e:
        say(str(e))
        return

    target = str(decision.get("target_device", "NONE")).upper()
    command_type = str(decision.get("command_type", "CHAT")).upper()
    payload = decision.get("payload") or {}
    spoken = decision.get("spoken_response", "Entendido.")

    if target == "WINDOWS":
        say(actions.execute(command_type, payload))
    elif target == "ANDROID":
        if SUPABASE is None:
            say("No tengo Supabase configurado para enviar la orden al móvil.")
            return
        record = SUPABASE.insert_command("WINDOWS", "ANDROID", command_type, payload)
        say(spoken if record else "No pude enviar la orden al móvil.")
    else:
        say(spoken)


def listen_once(text: str | None = None) -> None:
    if text is None:
        say("Escuchando…")
        text = listen()
    if text:
        handle_text(text)


# --- órdenes remotas ---------------------------------------------------------
def on_remote_command(record: dict) -> None:
    """Callback de Supabase: orden originada en Android."""
    command_id = record.get("id")
    command_type = str(record.get("command_type", "CHAT")).upper()
    payload = record.get("payload_json") or {}
    log.info("Comando remoto %s: %s %s", command_id, command_type, payload)

    if SUPABASE is None or not command_id:
        return

    try:
        SUPABASE.update_command(command_id, "PROCESSING")
        result = actions.execute(command_type, payload)
        SUPABASE.update_command(command_id, "COMPLETED", response_text=result)
        say(result)
    except Exception as e:  # nunca tumbar el hilo del listener
        log.exception("Fallo ejecutando %s", command_type)
        SUPABASE.update_command(command_id, "FAILED", error_text=str(e))
        say(f"No pude completar la orden: {e}")


def _heartbeat_loop() -> None:
    while True:
        if SUPABASE is not None:
            SUPABASE.heartbeat(CFG.get("device_name", "Mi PC"), CFG.get("platform", "Windows"))
        time.sleep(60)


# --- arranque ----------------------------------------------------------------
def main() -> None:
    global SUPABASE

    parser = argparse.ArgumentParser(description="JARVIS Windows Agent")
    parser.add_argument("--headless", action="store_true", help="Modo consola, sin bandeja")
    parser.add_argument("--login", action="store_true", help="Guardar credenciales y salir")
    args = parser.parse_args()

    if args.login:
        from gui_config import open_config_window
        open_config_window()
        return

    SUPABASE = _build_supabase()
    if SUPABASE is not None:
        try:
            SUPABASE.login()
            threading.Thread(
                target=SUPABASE.listen_realtime,
                args=(on_remote_command, int(CFG.get("poll_interval_seconds", 3))),
                daemon=True,
            ).start()
            threading.Thread(target=_heartbeat_loop, daemon=True).start()
            log.info("Escuchando órdenes remotas (Supabase Realtime).")
        except AuthError as e:
            log.error("No pude iniciar sesión en Supabase: %s", e)
            say("Revisa tu correo y contraseña de Supabase en la configuración.")
            SUPABASE = None
    else:
        log.warning("Supabase no configurado: solo funcionará el modo local (voz en la PC).")

    def quit_app() -> None:
        if SUPABASE is not None:
            SUPABASE.stop()
        log.info("JARVIS detenido.")

    if args.headless:
        from tray_app import run_headless
        run_headless(listen_once, quit_app)
    else:
        from tray_app import run_tray
        run_tray(
            on_listen_once=lambda: listen_once(),
            on_open_config=lambda: __import__("gui_config").open_config_window(),
            on_quit=quit_app,
        )


if __name__ == "__main__":
    main()
