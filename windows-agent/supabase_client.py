"""Cliente Supabase para Windows: Auth + REST + Realtime WebSocket + polling.

Seguridad: NO se usa la anon key como si fuera usuario. Se inicia sesión con
Supabase Auth (email + contraseña) y se usan los JWT del usuario, de modo que
las políticas RLS `auth.uid() = user_id` de schema.sql funcionan de verdad.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from datetime import datetime, timezone

import requests

log = logging.getLogger("jarvis.supabase")


class AuthError(RuntimeError):
    pass


class SupabaseClient:
    def __init__(self, url: str, anon_key: str, email: str = "", password: str = ""):
        self.url = url.rstrip("/")
        self.anon_key = anon_key
        self.email = email
        self._password = password

        self.access_token: str | None = None
        self.refresh_token: str | None = None
        self.user_id: str | None = None
        self._expires_at: float = 0.0
        self._lock = threading.Lock()
        self._stop = threading.Event()

    # --- Auth ---------------------------------------------------------------
    def login(self) -> None:
        if not self.email or not self._password:
            raise AuthError("Faltan email y contraseña de Supabase en la configuración.")
        r = requests.post(
            f"{self.url}/auth/v1/token",
            params={"grant_type": "password"},
            headers={"apikey": self.anon_key, "Content-Type": "application/json"},
            json={"email": self.email, "password": self._password},
            timeout=20,
        )
        if r.status_code >= 400:
            raise AuthError(f"Login fallido ({r.status_code}): {r.text[:200]}")
        data = r.json()
        with self._lock:
            self.access_token = data["access_token"]
            self.refresh_token = data.get("refresh_token")
            self.user_id = data["user"]["id"]
            self._expires_at = time.time() + float(data.get("expires_in", 3600)) - 120
        log.info("Sesión Supabase iniciada (%s).", self.email)

    def ensure_token(self) -> None:
        """Renueva el access token si está por caducar."""
        if self.access_token and time.time() < self._expires_at:
            return
        if self.refresh_token:
            r = requests.post(
                f"{self.url}/auth/v1/token",
                params={"grant_type": "refresh_token"},
                headers={"apikey": self.anon_key, "Content-Type": "application/json"},
                json={"refresh_token": self.refresh_token},
                timeout=20,
            )
            if r.status_code < 400:
                data = r.json()
                with self._lock:
                    self.access_token = data["access_token"]
                    self.refresh_token = data.get("refresh_token", self.refresh_token)
                    self._expires_at = time.time() + float(data.get("expires_in", 3600)) - 120
                return
        self.login()

    # --- REST ---------------------------------------------------------------
    def _headers(self) -> dict:
        self.ensure_token()
        return {
            "apikey": self.anon_key,
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }

    def fetch_pending(self) -> list[dict]:
        self.ensure_token()
        r = requests.get(
            f"{self.url}/rest/v1/device_commands",
            headers=self._headers(),
            params={
                "target_device": "eq.WINDOWS",
                "status": "in.(PENDING,PROCESSING)",
                "order": "created_at.asc",
                "limit": "10",
            },
            timeout=15,
        )
        if r.status_code >= 400:
            log.debug("fetch_pending %s: %s", r.status_code, r.text[:200])
            return []
        return r.json()

    def update_command(self, command_id: str, status: str,
                       response_text: str = "", error_text: str = "") -> None:
        payload: dict = {"status": status, "response_text": response_text}
        if error_text:
            payload["error_text"] = error_text
        # completed_at no se envía como texto: lo marca el trigger de la BD.
        r = requests.patch(
            f"{self.url}/rest/v1/device_commands",
            headers=self._headers(),
            params={"id": f"eq.{command_id}"},
            json=payload,
            timeout=15,
        )
        if r.status_code >= 400:
            log.error("update_command falló %s: %s", r.status_code, r.text[:200])

    def insert_command(self, source: str, target: str, command_type: str, payload: dict) -> dict | None:
        self.ensure_token()
        r = requests.post(
            f"{self.url}/rest/v1/device_commands",
            headers=self._headers(),
            json={
                "user_id": self.user_id,
                "source_device": source,
                "target_device": target,
                "command_type": command_type,
                "payload_json": payload,
                "status": "PENDING",
            },
            timeout=15,
        )
        if r.status_code >= 400:
            log.error("insert_command falló %s: %s", r.status_code, r.text[:200])
            return None
        rows = r.json()
        return rows[0] if isinstance(rows, list) and rows else None

    def heartbeat(self, device_name: str, platform_name: str) -> None:
        """Upsert del dispositivo (online + last_seen)."""
        try:
            self.ensure_token()
            headers = self._headers()
            headers["Prefer"] = "resolution=merge-duplicates,return=representation"
            r = requests.post(
                f"{self.url}/rest/v1/devices",
                headers=headers,
                params={"on_conflict": "user_id,device_name"},
                json={
                    "user_id": self.user_id,
                    "device_name": device_name,
                    "device_type": "WINDOWS",
                    "platform": platform_name,
                    "is_online": True,
                    # PostgREST no evalúa SQL: se envía un timestamp ISO real.
                    "last_seen_at": datetime.now(timezone.utc).isoformat(),
                },
                timeout=15,
            )
            if r.status_code >= 400:
                log.debug("heartbeat %s: %s", r.status_code, r.text[:200])
        except Exception as e:  # nunca romper el hilo principal
            log.debug("heartbeat fallo: %s", e)

    # --- Realtime WebSocket ---------------------------------------------------
    def listen_realtime(self, on_command, poll_interval: int = 3) -> None:
        """Bloqueante: WebSocket con reintentos; si falla, polling REST."""
        while not self._stop.is_set():
            try:
                self._listen_ws(on_command)
            except Exception as e:
                log.warning("Realtime no disponible (%s). Polling cada %ss.", e, poll_interval)
                self._poll_loop(on_command, poll_interval)
                time.sleep(5)

    def _listen_ws(self, on_command) -> None:
        import websocket  # websocket-client

        self.ensure_token()
        ref = self.url.split("//")[-1].split(".")[0]
        ws_url = (
            f"wss://{ref}.supabase.co/realtime/v1/websocket"
            f"?apikey={self.anon_key}&vsn=1.0.0"
        )
        ws = websocket.create_connection(
            ws_url,
            timeout=30,
            header=[f"apikey: {self.anon_key}", f"Authorization: Bearer {self.access_token}"],
        )
        join = {
            "topic": "realtime:public:device_commands",
            "event": "phx_join",
            "payload": {
                "config": {
                    "broadcast": {"ack": False, "self": False},
                    "presence": {"key": ""},
                    "postgres_changes": [{
                        "event": "INSERT",
                        "schema": "public",
                        "table": "device_commands",
                        "filter": f"user_id=eq.{self.user_id}",
                    }],
                },
                "access_token": self.access_token,
            },
            "ref": "1",
        }
        ws.send(json.dumps(join))
        log.info("Supabase Realtime conectado (device_commands).")

        while not self._stop.is_set():
            raw = ws.recv()
            if not raw:
                continue
            msg = json.loads(raw)
            if msg.get("event") == "phx_reply" and msg.get("payload", {}).get("status") != "ok":
                raise RuntimeError(f"Join rechazado: {msg.get('payload')}")
            record = (
                msg.get("payload", {}).get("data", {}).get("record", {})
                if msg.get("event") == "postgres_changes" else {}
            )
            if record.get("target_device") == "WINDOWS" and record.get("status") == "PENDING":
                on_command(record)

    def _poll_loop(self, on_command, poll_interval: int) -> None:
        seen: set[str] = set()
        while not self._stop.is_set():
            for record in self.fetch_pending():
                if record["id"] not in seen:
                    seen.add(record["id"])
                    on_command(record)
            time.sleep(poll_interval)

    def stop(self) -> None:
        self._stop.set()
