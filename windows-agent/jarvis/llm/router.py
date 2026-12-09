"""
JARVIS — LLM Router (BYOK) para Windows.

Proveedores soportados (todos con API gratuita):
  Groq, Google AI Studio / Gemini, OpenRouter, Cerebras, Mistral.

Características:
  - El usuario ingresa sus propias API keys (BYOK): nunca hay claves del desarrollador.
  - Rotación automática (fallback): si un proveedor responde 429 / 503 / timeout,
    el router salta al siguiente proveedor activo SIN interrumpir al usuario.
  - Soporte para Function Calling / JSON estructurado.
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from typing import Any, Optional

import httpx

# ---- Claves ----------------------------------------------------------------


@dataclass
class LLMError(Exception):
    """Error de un proveedor, con la status code y si es retryable."""
    provider: str
    status_code: int
    message: str

    @property
    def retryable(self) -> bool:
        return self.status_code in (429, 503) or self.status_code >= 500


# ---- Modelos de conversación ------------------------------------------------


@dataclass
class Message:
    role: str          # "system" | "user" | "assistant" | "tool"
    content: str
    tool_call_id: Optional[str] = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"role": self.role, "content": self.content}
        if self.tool_call_id:
            d["tool_call_id"] = self.tool_call_id
        if self.tool_calls:
            d["tool_calls"] = self.tool_calls
        return d


@dataclass
class ToolSpec:
    """Función que el modelo puede invocar (function calling)."""
    name: str
    description: str
    parameters: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


# ---- Proveedores (OpenAI-compatible) --------------------------------------

# Cada proveedor define: base_url, default_model, y un prefix para el
# prefijo de la key (las keys se guardan localmente por el usuario).
PROVIDERS: dict[str, dict[str, Any]] = {
    "groq": {
        "label": "Groq",
        "base_url": "https://api.groq.com/openai/v1/chat/completions",
        "default_model": "llama-3.3-70b-versatile",
        "models": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant",
                   "llama-3.1-70b-versatile", "mixtral-8x7b-32768"],
    },
    "gemini": {
        # Google AI Studio / Gemini via endpoint OpenAI-compatible
        "label": "Google AI Studio (Gemini)",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "default_model": "gemini-2.0-flash",
        "models": ["gemini-2.0-flash", "gemini-1.5-flash", "gemini-1.5-pro"],
    },
    "openrouter": {
        "label": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1/chat/completions",
        "default_model": "meta-llama/llama-3.3-70b-instruct:free",
        "models": ["meta-llama/llama-3.3-70b-instruct:free",
                   "google/gemini-2.0-flash-exp:free",
                   "deepseek/deepseek-chat:free",
                   "qwen/qwen-2.5-72b-instruct:free"],
    },
    "cerebras": {
        "label": "Cerebras",
        "base_url": "https://api.cerebras.ai/v1/chat/completions",
        "default_model": "llama3.1-8b",
        "models": ["llama3.1-8b", "llama-3.3-70b"],
    },
    "mistral": {
        "label": "Mistral",
        "base_url": "https://api.mistral.ai/v1/chat/completions",
        "default_model": "mistral-large-latest",
        "models": ["mistral-large-latest", "mistral-small-latest",
                   "open-mistral-nemo"],
    },
}


def _normalize_tools(tools: list[ToolSpec]) -> list[dict[str, Any]]:
    return [t.to_dict() for t in tools]


# ---- Router ----------------------------------------------------------------


class LLMRouter:
    """
    Router BYOK con rotación automática entre proveedores.

    El orden de prioridad es el orden de la lista `order`; si un proveedor
    devuelve error retryable (429/503/5xx/timeout), se salta al siguiente.
    """

    def __init__(
        self,
        keys: dict[str, str],          # {provider_id: api_key}
        order: list[str],              # ["groq", "gemini", ...] — prioridad
        timeout: float = 60.0,
        retries_per_provider: int = 1,
    ) -> None:
        self.keys = keys
        self.order = [p for p in order if p in PROVIDERS and keys.get(p)]
        self.timeout = timeout
        self.retries_per_provider = retries_per_provider

    # -- helpers -------------------------------------------------------------

    def available_providers(self) -> list[str]:
        return list(self.order)

    def _provider_config(self, provider: str) -> dict[str, Any]:
        return PROVIDERS[provider]

    # -- llamada ------------------------------------------------------------

    def chat(
        self,
        messages: list[Message],
        tools: Optional[list[ToolSpec]] = None,
        *,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        json_mode: bool = False,
    ) -> tuple[str, dict[str, Any]]:
        """
        Envía la conversación y devuelve (texto, meta).

        - Intenta el proveedor indicado (o el primero disponible).
        - En error retryable, rota al siguiente.
        - Devuelve el texto de la respuesta y un dict con el modelo usado,
          los tool_calls (si el modelo pidió ejecutar algo) y el proveedor.
        """
        if not self.order:
            raise LLMError("router", 0, "No hay API keys configuradas (BYOK)")

        last_error: Optional[LLMError] = None
        for provider_id in self.order:
            if provider and provider_id != provider:
                continue
            try:
                return self._call_provider(
                    provider_id, messages, tools, model, json_mode
                )
            except LLMError as exc:
                last_error = exc
                if not exc.retryable:
                    # Error de auth/formato: no rota, falla de inmediato
                    raise
                # Error retryable: sigue al siguiente proveedor
                continue

        raise LLMError("router", 0,
                       f"Todos los proveedores fallaron. Último error: {last_error}")

    def _call_provider(
        self,
        provider: str,
        messages: list[Message],
        tools: Optional[list[ToolSpec]],
        model: Optional[str],
        json_mode: bool,
    ) -> tuple[str, dict[str, Any]]:
        cfg = self._provider_config(provider)
        api_key = self.keys[provider]
        payload: dict[str, Any] = {
            "model": model or cfg["default_model"],
            "messages": [m.to_dict() for m in messages],
            "temperature": 0.3,
        }
        if tools:
            payload["tools"] = _normalize_tools(tools)
            payload["tool_choice"] = "auto"
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        # Gemini (OpenAI-compat) también acepta esta header
        headers["User-Agent"] = "Jarvis/1.0 (BYOK-Router)"

        last_exc: Optional[Exception] = None
        for attempt in range(self.retries_per_provider + 1):
            try:
                with httpx.Client(timeout=self.timeout) as client:
                    resp = client.post(cfg["base_url"], json=payload, headers=headers)
                if resp.status_code == 200:
                    return self._parse_response(resp, provider, cfg)
                # Error de respuesta
                raise LLMError(provider, resp.status_code,
                               resp.text[:300] if resp.text else "empty body")
            except httpx.TimeoutException as exc:
                last_exc = exc
                if attempt < self.retries_per_provider:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                raise LLMError(provider, 504, f"timeout: {exc}") from exc
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt < self.retries_per_provider:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                raise LLMError(provider, 502, str(exc)) from exc
        raise LLMError(provider, 502, str(last_exc))

    @staticmethod
    def _parse_response(resp: httpx.Response, provider: str, cfg: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise LLMError(provider, 502, f"respuesta sin choices: {data}")
        message = choices[0].get("message") or {}
        text = message.get("content") or ""
        tool_calls = message.get("tool_calls") or []
        meta = {
            "provider": provider,
            "model": data.get("model", cfg["default_model"]),
            "tool_calls": tool_calls,
            "usage": data.get("usage", {}),
        }
        return text, meta

    # -- función de utilidad: decide si es comando local o remoto ------------

    def decide_command(self, user_text: str) -> dict[str, Any]:
        """
        Con Function Calling, decide si una petición es:
          - local:   acción en el mismo dispositivo
          - remote:  comando a enviar al otro dispositivo (Android <-> Windows)

        Devuelve un JSON: {decision, target_device, command_type, payload, reasoning}
        """
        messages = [
            Message(
                role="system",
                content=(
                    "Eres el orquestador de JARVIS. Analiza la petición del usuario "
                    "y decide si se ejecuta LOCALMENTE o se envía al OTRO dispositivo. "
                    "Responde SOLO con JSON estructurado."
                ),
            ),
            Message(role="user", content=user_text),
        ]
        tools = [
            ToolSpec(
                name="execute_local_action",
                description="Ejecutar una acción en el dispositivo actual (abrir app, "
                            "volumen, multimedia, escribir texto, apagar, etc.).",
                parameters={
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["OPEN_APP", "OPEN_URL", "WRITE_TEXT",
                                     "VOLUME", "MEDIA_CONTROL", "SYSTEM_POWER",
                                     "NOTIFY", "OTHER"],
                        },
                        "payload": {
                            "type": "object",
                            "description": "Argumentos de la acción (app, url, text, ...)",
                        },
                    },
                    "required": ["action", "payload"],
                },
            ),
            ToolSpec(
                name="send_remote_command",
                description="Enviar un comando al otro dispositivo del usuario "
                            "(Android o Windows) a través de Supabase.",
                parameters={
                    "type": "object",
                    "properties": {
                        "target_device": {
                            "type": "string",
                            "enum": ["ANDROID", "WINDOWS"],
                        },
                        "command_type": {
                            "type": "string",
                            "enum": ["OPEN_URL", "OPEN_APP", "WRITE_TEXT",
                                     "SYSTEM_POWER", "NOTIFY", "VOLUME", "OTHER"],
                        },
                        "payload": {"type": "object"},
                    },
                    "required": ["target_device", "command_type", "payload"],
                },
            ),
        ]
        text, meta = self.chat(messages, tools=tools, json_mode=True)

        # Si el modelo invocó una herramienta, respetar su decisión
        if meta.get("tool_calls"):
            call = meta["tool_calls"][0]
            fn = call.get("function", {})
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            if fn.get("name") == "send_remote_command":
                args["decision"] = "remote"
            elif fn.get("name") == "execute_local_action":
                args["decision"] = "local"
            return args

        # Fallback: intentar parsear el JSON de la respuesta
        try:
            parsed = json.loads(text)
            return parsed
        except json.JSONDecodeError:
            # Si no hay JSON, asumimos que la petición es local
            return {
                "decision": "local",
                "target_device": None,
                "command_type": "OTHER",
                "payload": {"text": user_text},
                "reasoning": text[:200],
            }
