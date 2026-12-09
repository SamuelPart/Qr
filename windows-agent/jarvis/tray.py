"""
Icono de System Tray para el agente Windows.

Muestra el estado del router (proveedores BYOK disponibles) y un menú para:
  - Abrir la ventana de configuración
  - Ver proveedores configurados
  - Salir
"""

from __future__ import annotations

import logging
from typing import Any

from .llm import LLMRouter


def build_tray_icon(router: LLMRouter, logger: logging.Logger) -> Any:
    import pystray
    from PIL import Image, ImageDraw

    # Icono sencillo (círculo azul con "J")
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((4, 4, 60, 60), fill=(30, 100, 220, 255))
    draw.text((28, 22), "J", fill=(255, 255, 255, 255))

    def on_configure(icon: Any, item: Any) -> None:
        logger.info("Abrir ventana de configuración (próxima fase)")

    def on_show_providers(icon: Any, item: Any) -> None:
        logger.info("Proveedores BYOK disponibles: %s", router.available_providers)

    def on_exit(icon: Any, item: Any) -> None:
        logger.info("JARVIS Windows agent: saliendo")
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem("Configuración", on_configure, default=True),
        pystray.MenuItem("Proveedores activos", on_show_providers),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Salir", on_exit),
    )

    return pystray.Icon("jarvis", image, "JARVIS — Windows Agent", menu)
