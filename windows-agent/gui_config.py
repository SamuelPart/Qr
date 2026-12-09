"""Ventana de configuración (tkinter, sin dependencias extra).

Guarda: URL/anon key Supabase, correo y contraseña (para Auth), nombre del
equipo y las 5 API keys BYOK. Los secretos van al keyring / archivo cifrado.
"""
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox

import config_store

DEFAULT_MODELS = {
    "groq": "llama-3.3-70b-versatile",
    "gemini": "gemini-2.0-flash",
    "openrouter": "meta-llama/llama-3.3-70b-instruct:free",
    "cerebras": "llama-3.3-70b",
    "mistral": "mistral-small-latest",
}

PROVIDERS = [
    ("groq", "Groq — console.groq.com/keys"),
    ("gemini", "Google AI Studio / Gemini — aistudio.google.com"),
    ("openrouter", "OpenRouter — openrouter.ai/keys"),
    ("cerebras", "Cerebras — cloud.cerebras.ai"),
    ("mistral", "Mistral — console.mistral.ai"),
]


def open_config_window(on_saved=None) -> None:
    cfg = config_store.load_config()
    secrets = config_store.load_secrets()
    entries: dict[str, tk.Entry] = {}

    root = tk.Tk()
    root.title("JARVIS — Configuración")
    root.geometry("560x760")
    root.configure(bg="#0A0F19")
    root.resizable(False, False)

    def add_field(label: str, key: str, value: str, secret: bool = False, pad: int = 6):
        tk.Label(root, text=label, bg="#0A0F19", fg="#9FB3C8",
                 anchor="w", font=("Segoe UI", 9)).pack(fill="x", padx=16, pady=(pad, 0))
        entry = tk.Entry(root, show="•" if secret else "", bg="#121A28", fg="#E6F1FF",
                         insertbackground="#38BDF8", relief="flat")
        entry.insert(0, value)
        entry.pack(fill="x", padx=16, ipady=5)
        entries[key] = entry

    tk.Label(root, text="J.A.R.V.I.S.", bg="#0A0F19", fg="#38BDF8",
             font=("Segoe UI", 18, "bold")).pack(pady=(16, 0))
    tk.Label(root, text="Configuración del agente Windows", bg="#0A0F19", fg="#64748B",
             font=("Segoe UI", 9)).pack(pady=(0, 6))

    add_field("Supabase Project URL", "supabase_url", cfg.get("supabase_url", ""))
    add_field("Supabase anon key", "supabase_anon_key", cfg.get("supabase_anon_key", ""), secret=True)
    add_field("Correo (Supabase Auth)", "supabase_email", cfg.get("supabase_email", ""))
    add_field("Contraseña (Supabase Auth)", "supabase_password",
              secrets.get("supabase_password", ""), secret=True)
    add_field("Nombre de este equipo", "device_name", cfg.get("device_name", "Mi PC"))

    tk.Label(root, text="API keys gratuitas (BYOK) — basta una activa",
             bg="#0A0F19", fg="#38BDF8", font=("Segoe UI", 9, "bold")).pack(
        fill="x", padx=16, pady=(14, 0))

    for name, label in PROVIDERS:
        add_field(label, f"key_{name}", secrets.get(name, ""), secret=True, pad=5)

    status = tk.Label(root, text="", bg="#0A0F19", fg="#7DD3FC", font=("Segoe UI", 9))

    def save() -> None:
        cfg["supabase_url"] = entries["supabase_url"].get().strip()
        cfg["supabase_anon_key"] = entries["supabase_anon_key"].get().strip()
        cfg["supabase_email"] = entries["supabase_email"].get().strip()
        cfg["device_name"] = entries["device_name"].get().strip() or "Mi PC"
        existing = {p.get("name"): p for p in cfg.get("providers", [])}
        cfg["providers"] = [
            {
                "name": name,
                "model": existing.get(name, {}).get("model") or DEFAULT_MODELS[name],
                "enabled": existing.get(name, {}).get("enabled", True),
            }
            for name, _ in PROVIDERS
        ]
        config_store.save_config(cfg)

        to_store = {"supabase_password": entries["supabase_password"].get().strip()}
        to_store.update({name: entries[f"key_{name}"].get().strip() for name, _ in PROVIDERS})
        config_store.save_secrets(to_store)

        status.config(text="Guardado ✓  (reinicia JARVIS para aplicar)")
        if on_saved:
            threading.Thread(target=on_saved, daemon=True).start()

    tk.Button(root, text="Guardar", command=save, bg="#38BDF8", fg="#03121F",
              activebackground="#7DD3FC", relief="flat",
              font=("Segoe UI", 10, "bold")).pack(fill="x", padx=16, pady=(16, 4))

    status.pack(pady=(0, 10))
    root.mainloop()
