"""Voz en Windows: TTS con edge-tts (natural, gratis) y STT con SpeechRecognition."""
from __future__ import annotations

import asyncio
import logging
import tempfile
from pathlib import Path

log = logging.getLogger("jarvis.voice")
DEFAULT_VOICE = "es-ES-AlvaroNeural"


def speak(text: str, voice: str = DEFAULT_VOICE) -> None:
    """Reproduce `text` con edge-tts (bloqueante, dura lo que la frase)."""
    if not text:
        return
    try:
        import edge_tts
    except ImportError:
        log.error("edge-tts no instalado.")
        return

    async def _save() -> Path:
        tmp = Path(tempfile.gettempdir()) / "jarvis_tts.mp3"
        await edge_tts.Communicate(text, voice).save(str(tmp))
        return tmp

    try:
        mp3 = asyncio.run(_save())
    except Exception as e:
        log.warning("TTS falló: %s", e)
        return

    try:
        import pygame
        pygame.mixer.init()
        pygame.mixer.music.load(str(mp3))
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.Clock().tick(20)
        pygame.mixer.quit()
    except Exception:
        # Sin pygame: abrir con el reproductor predeterminado de Windows.
        import os
        try:
            os.startfile(str(mp3))  # noqa: S606 - archivo temporal propio
        except Exception as e:
            log.warning("No se pudo reproducir el audio: %s", e)


def listen(timeout: int = 8, language: str = "es-ES") -> str | None:
    """Escucha una frase del micrófono y la devuelve como texto."""
    try:
        import speech_recognition as sr
    except ImportError:
        log.error("SpeechRecognition no instalado.")
        return None

    recognizer = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.4)
            audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=15)
    except Exception as e:
        log.debug("No se capturó audio: %s", e)
        return None

    try:
        return recognizer.recognize_google(audio, language=language)
    except Exception as e:
        log.warning("STT falló: %s", e)
        return None
