"""
JARVIS — Windows agent (entry point).

Emplaza el agente en segundo plano (System Tray), carga la configuración,
inicia el LLM Router (BYOK) y se suscribe a Supabase Realtime para recibir
comandos del dispositivo Android.

Ejecutar:
    python jarvis_windows.py
o empaquetado:
    jarvis-windows.exe
"""

from __future__ import annotations

import logging
import sys

import jarvis
from jarvis.config import AppConfig
from jarvis.llm import LLMRouter
from jarvis.llm.providers import DEFAULT_ORDER, load_keys, load_order
from jarvis.secrets import all_keys


def setup_logging() -> logging.Logger:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    return logging.getLogger("jarvis")


def build_router(cfg: AppConfig) -> LLMRouter:
    """Inicializa el router con las keys BYOK y el orden de rotación."""
    keys = all_keys() or load_keys(cfg_keys_path())
    order = load_order(cfg_order_path())
    router = LLMRouter(keys=keys, order=order)
    return router


def cfg_keys_path() -> str:
    import os
    return os.path.join(os.path.expanduser("~"), ".jarvis", "keys.json")


def cfg_order_path() -> str:
    import os
    return os.path.join(os.path.expanduser("~"), ".jarvis", "order.json")


def main() -> int:
    logger = setup_logging()
    logger.info("JARVIS Windows agent — iniciando")

    cfg = AppConfig.from_env()
    if not cfg.supabase_url or not cfg.supabase_anon_key:
        logger.warning(
            "SUPABASE_URL / SUPABASE_ANON_KEY no definidos. "
            "El agente no podrá recibir comandos. Edita .env."
        )

    router = build_router(cfg)
    logger.info("Proveedores BYOK disponibles: %s", router.available_providers)

    # --- Conexión a Supabase Realtime (comandos remotos) ---
    try:
        from jarvis.realtime import RealtimeListener

        listener = RealtimeListener(cfg, router, logger)
        listener.start()
    except Exception as exc:  # noqa: BLE001
        logger.error("No se pudo iniciar Realtime: %s", exc)

    # --- System Tray ---
    try:
        import pystray
        from jarvis.tray import build_tray_icon

        icon = build_tray_icon(router, logger)
        icon.run()
        return 0
    except Exception as exc:  # noqa: BLE001
        logger.error("No se pudo iniciar la bandeja: %s", exc)
        logger.info("JARVIS sigue corriendo en consola. Presiona Ctrl+C para salir.")
        try:
            import time
            while True:
                time.sleep(60)
        except KeyboardInterrupt:
            return 0


if __name__ == "__main__":
    sys.exit(main())
