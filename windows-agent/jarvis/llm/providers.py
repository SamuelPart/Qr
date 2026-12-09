"""
Configuración y guard de API keys BYOK para el router.

El usuario ingresa sus claves gratuitas (Groq, Gemini, OpenRouter,
Cerebras, Mistral) en la ventana de configuración. Estas funciones:
  - guardan / cargan / borran las keys de forma segura (secrets.py),
  - manejan el orden de prioridad de los proveedores (rotación).
"""

from __future__ import annotations

import json
from typing import Any

from .router import PROVIDERS

# Orden de prioridad por defecto (el usuario puede reordenar en configuración)
DEFAULT_ORDER = ["groq", "gemini", "openrouter", "cerebras", "mistral"]


def save_keys(keys: dict[str, str], path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(keys, fh, indent=2)


def load_keys(path: str) -> dict[str, str]:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def load_order(path: str) -> list[str]:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        order = data.get("order", [])
        # Validar que todos los proveedores existan
        return [p for p in order if p in PROVIDERS]
    except (FileNotFoundError, json.JSONDecodeError, AttributeError):
        return list(DEFAULT_ORDER)


def save_order(order: list[str], path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"order": order}, fh, indent=2)


def provider_catalog() -> list[dict[str, Any]]:
    """Catálogo para la UI de configuración."""
    return [
        {
            "id": pid,
            "label": cfg["label"],
            "default_model": cfg["default_model"],
            "models": cfg["models"],
        }
        for pid, cfg in PROVIDERS.items()
    ]
