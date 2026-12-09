"""Icono en la bandeja del sistema (System Tray) para JARVIS Windows."""
from __future__ import annotations

import logging
import threading

log = logging.getLogger("jarvis.tray")


def _make_icon_image():
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (64, 64), (10, 15, 25))
    draw = ImageDraw.Draw(img)
    draw.ellipse((12, 12, 52, 52), fill=(56, 189, 248))
    draw.ellipse((22, 22, 42, 42), fill=(10, 15, 25))
    draw.ellipse((28, 28, 36, 36), fill=(125, 211, 252))
    return img


def run_tray(on_listen_once, on_open_config, on_quit) -> None:
    """Bloqueante: muestra el icono y atiende el menú. Llamar en el hilo principal."""
    import pystray

    image = _make_icon_image()

    def _listen(icon, item):
        threading.Thread(target=on_listen_once, daemon=True).start()

    def _config(icon, item):
        threading.Thread(target=on_open_config, daemon=True).start()

    def _exit(icon, item):
        icon.stop()
        on_quit()

    menu = pystray.Menu(
        pystray.MenuItem("Escuchar ahora", _listen, default=True),
        pystray.MenuItem("Configuración...", _config),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Salir", _exit),
    )
    icon = pystray.Icon("jarvis", image, "JARVIS — asistente de voz", menu)
    log.info("JARVIS en la bandeja del sistema.")
    icon.run()


def run_headless(on_listen, on_quit) -> None:
    """Modo consola: escribe la orden como texto o 'voz' para usar el micrófono."""
    print("JARVIS (modo consola).")
    print("  'voz'  -> escuchar por micrófono")
    print("  'salir'-> terminar")
    while True:
        try:
            text = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() in ("salir", "exit", "quit"):
            break
        if text.lower() in ("voz", "escuchar"):
            on_listen()
        elif text:
            on_listen(text)
    on_quit()
