"""Router BYOK de LLMs con fallback automatico (estilo FreeLLMAPI).

Prueba los proveedores activos en orden. Ante 429 / 503 / 408 / timeout / 5xx
salta al siguiente sin interrumpir al usuario. Devuelve SIEMPRE JSON
estructurado con el contrato compartido Android <-> Windows:

    {
      "target_device": "ANDROID" | "WINDOWS" | "NONE",
      "command_type": "OPEN_URL|OPEN_APP|TYPE_TEXT|SHUTDOWN|RESTART|LOCK|
                       SET_VOLUME|MEDIA_CONTROL|SYSTEM_STATUS|CHAT|UNKNOWN",
      "payload": {...},
      "spoken_response": "texto para TTS",
      "confidence": 0.0-1.0
    }
"""
from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass

import requests

log = logging.getLogger("jarvis.llm")

SYSTEM_PROMPT = """Eres JARVIS, un asistente de voz en español.
Responde SOLO con JSON valido (sin markdown, sin texto extra) con esta forma:
{"target_device":"ANDROID|WINDOWS|NONE","command_type":"OPEN_URL|OPEN_APP|TYPE_TEXT|SHUTDOWN|RESTART|LOCK|SET_VOLUME|MEDIA_CONTROL|SYSTEM_STATUS|CHAT|UNKNOWN","payload":{},"spoken_response":"...","confidence":0.0}
Reglas:
- Si la orden es para la computadora (abrir paginas/programas, escribir, volumen, apagar), target_device=WINDOWS.
- Si es para el celular (alarma, llamada, mapas, SMS, abrir app del movil), target_device=ANDROID.
- Si es solo conversacion, target_device=NONE y command_type=CHAT.
- SHUTDOWN/RESTART: pon payload {"confirm": false} salvo que el usuario confirme explicitamente.
- OPEN_URL: payload {"url": "https://..."}.
- TYPE_TEXT: payload {"text": "..."}.
- SET_VOLUME: payload {"level": 0-100}.
- MEDIA_CONTROL: payload {"action": "play|pause|next|previous|mute|unmute"}.
"""

RETRYABLE = {408, 429, 500, 502, 503, 504}


@dataclass
class Provider:
    name: str
    api_key: str
    model: str
    enabled: bool = True


class AllProvidersFailed(RuntimeError):
    pass


def _extract_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if not m:
            raise
        return json.loads(m.group(0))


def _call_openai_compatible(url: str, key: str, model: str, user_text: str, timeout: int) -> str:
    r = requests.post(
        url,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_text},
            ],
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        },
        timeout=timeout,
    )
    if r.status_code in RETRYABLE:
        raise _Retryable(f"{r.status_code}")
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def _call_gemini(key: str, model: str, user_text: str, timeout: int) -> str:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={key}"
    )
    r = requests.post(
        url,
        headers={"Content-Type": "application/json"},
        json={
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"parts": [{"text": user_text}]}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
        },
        timeout=timeout,
    )
    if r.status_code in RETRYABLE:
        raise _Retryable(f"{r.status_code}")
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]


class _Retryable(Exception):
    pass


class LlmRouter:
    """Enruta entre proveedores BYOK con fallback automatico."""

    def __init__(self, providers: list[Provider], timeout: int = 20):
        self.providers = [p for p in providers if p.enabled and p.api_key.strip()]
        self.timeout = timeout

    def route(self, user_text: str) -> dict:
        if not self.providers:
            raise AllProvidersFailed(
                "Sin API keys configuradas. Abre Configuracion y pega al menos una key gratuita."
            )
        last_error: Exception | None = None
        for provider in self.providers:
            try:
                log.info("LLM -> %s (%s)", provider.name, provider.model)
                raw = self._call(provider, user_text)
                parsed = _extract_json(raw)
                parsed.setdefault("target_device", "NONE")
                parsed.setdefault("command_type", "CHAT")
                parsed.setdefault("payload", {})
                parsed.setdefault("spoken_response", "Entendido.")
                parsed.setdefault("confidence", 0.5)
                return parsed
            except _Retryable as e:
                last_error = e
                log.warning("Proveedor %s limitado (%s), probando siguiente...", provider.name, e)
                time.sleep(0.5)
                continue
            except (requests.Timeout, requests.ConnectionError) as e:
                last_error = e
                log.warning("Proveedor %s timeout/red, probando siguiente...", provider.name)
                continue
            except Exception as e:  # 401/403 u otro error: tambien probar el siguiente
                last_error = e
                log.warning("Proveedor %s fallo (%s), probando siguiente...", provider.name, e)
                continue
        raise AllProvidersFailed(f"Todos los proveedores fallaron. Ultimo error: {last_error}")

    def _call(self, p: Provider, user_text: str) -> str:
        if p.name == "groq":
            return _call_openai_compatible(
                "https://api.groq.com/openai/v1/chat/completions", p.api_key, p.model, user_text, self.timeout)
        if p.name == "openrouter":
            return _call_openai_compatible(
                "https://openrouter.ai/api/v1/chat/completions", p.api_key, p.model, user_text, self.timeout)
        if p.name == "cerebras":
            return _call_openai_compatible(
                "https://api.cerebras.ai/v1/chat/completions", p.api_key, p.model, user_text, self.timeout)
        if p.name == "mistral":
            return _call_openai_compatible(
                "https://api.mistral.ai/v1/chat/completions", p.api_key, p.model, user_text, self.timeout)
        if p.name == "gemini":
            return _call_gemini(p.api_key, p.model, user_text, self.timeout)
        raise ValueError(f"Proveedor desconocido: {p.name}")
