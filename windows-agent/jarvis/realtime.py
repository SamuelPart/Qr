"""
Listener de Supabase Realtime para el agente Windows.

Se suscribe al canal de `device_commands` y, al recibir un comando dirigido
a este dispositivo (target_device='WINDOWS'), ejecuta la acción localmente
y actualiza el `status` (COMPLETED/FAILED) con el `response_text`.

Nota: el agente debe estar autenticado (Auth) para que RLS filtre las rows
por su `user_id`. La suscripción se limita a comandos con target_device='WINDOWS'.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from .config import AppConfig
from .llm import LLMRouter

try:
    from supabase import create_client
except Exception:  # noqa: BLE001
    create_client = None  # type: ignore


class RealtimeListener:
    """Escucha comandos remotos y ejecuta acciones locales en Windows."""

    def __init__(self, cfg: AppConfig, router: LLMRouter, logger: logging.Logger) -> None:
        self.cfg = cfg
        self.router = router
        self.logger = logger
        self._client: Any = None
        self._running = False

    def start(self) -> None:
        if create_client is None:
            self.logger.warning(
                "El paquete 'supabase' no está instalado; el agente no recibirá "
                "comandos remotos. Instala requirements.txt."
            )
            return
        if not self.cfg.supabase_url or not self.cfg.supabase_anon_key:
            self.logger.warning("Falta SUPABASE_URL/SUPABASE_ANON_KEY; sin Realtime.")
            return

        self._client = create_client(self.cfg.supabase_url, self.cfg.supabase_anon_key)
        self._running = True
        self.logger.info(
            "Suscribiéndose a device_commands (target=WINDOWS, propio)..."
        )
        try:
            self._subscribe()
        except Exception as exc:  # noqa: BLE001
            self.logger.error("Error al suscribirse a Realtime: %s", exc)

    def _subscribe(self) -> None:
        """
        Suscripción Postgres Changes a device_commands.

        El cliente Supabase filtrará por RLS; nosotros añadimos los filtros
        de negocio: target_device='WINDOWS' y status='PENDING'.
        """
        postgrest = self._client.postgrest
        subscription = (
            postgrest
            .from_("device_commands")
            .select("id,user_id,command_type,payload_json,status,response_text")
            .eq("target_device", "WINDOWS")
            .eq("status", "PENDING")
            .subscribe(self._on_command)
        )
        # La suscripción es asíncrona; mantener la referencia alive
        self._subscription = subscription

    def _on_command(self, payload: Any) -> None:
        """Callback cuando llega un comando nuevo (INSERT)."""
        try:
            if payload is None:
                return
            # Postgres Changes: {new: {...}, old: {...}}
            new_row = getattr(payload, "new", None) or payload
            if not new_row:
                return
            command_id = new_row.get("id")
            command_type = new_row.get("command_type", "OTHER")
            command_payload = new_row.get("payload_json") or {}

            self.logger.info(
                "Comando remoto recibido: %s (%s) -> %s",
                command_type, command_id, command_payload,
            )

            # Ejecutar la acción localmente en Windows
            try:
                from .actions import execute_command
                response_text = execute_command(command_type, command_payload)
                ok = True
            except Exception as exc:  # noqa: BLE001
                self.logger.error("Error ejecutando comando: %s", exc)
                response_text = f"Error: {exc}"
                ok = False

            # Actualizar status (RLS permite al poseedor del comando)
            self._complete(command_id, ok, response_text)
        except Exception as exc:  # noqa: BLE001
            self.logger.error("Error en callback de comando: %s", exc)

    def _complete(self, command_id: str, ok: bool, response_text: str) -> None:
        try:
            self._client.postgrest.from_("device_commands").update(
                {
                    "status": "COMPLETED" if ok else "FAILED",
                    "response_text": response_text,
                    "completed_at": None,  # trigger lo llena
                }
            ).eq("id", command_id).execute()
        except Exception as exc:  # noqa: BLE001
            self.logger.warning("No se pudo actualizar el comando: %s", exc)

    def stop(self) -> None:
        self._running = False
