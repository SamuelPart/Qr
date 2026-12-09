# JARVIS — Asistente de voz inteligente (Android + Windows)

JARVIS es un **asistente de voz inteligente** que funciona como **un único sistema conectado** entre dos dispositivos:

- **Android** (`/android-app`): app pública para **Google Play Store** (Kotlin + Jetpack Compose).
- **Windows** (`/windows-agent`): agente en segundo plano que se empaqueta como **`.exe`** y se distribuye en **GitHub Releases**.

Si un usuario dice en su celular *"Jarvis, abre Chrome en mi PC"* o *"apaga mi computadora"*, la PC recibe la orden en tiempo real, la ejecuta y le devuelve la confirmación por voz.

## Arquitectura

```
                            ┌──────────────────────────────┐
                            │      Supabase (Puente)        │
                            │  Auth + Realtime + Postgres   │
                            └─────────▲───────────▲────────┘
                                      │ WebSocket│ INSERT/UPDATE
         HTTPS (LLM providers)         │          │
┌─────────────────────────────────────┘          │
│  ┌──────────────────┐        ┌──────────────────────────┐
│  │  ANDROID APP     │        │  WINDOWS AGENT (.exe)     │
│  │  Kotlin/Compose  │        │  Python (Tray + ventana)  │
│  │                  │        │                           │
│  │  🎤 Voz → texto  │        │  🎤 Listen (hotkey)       │
│  │  🤖 LLM Router   │◄──────►│  🤖 LLM Router (mismo)    │
│  │  📱 Acciones     │        │  🖥️ Acciones localmente  │
│  │  📤 Envía comando│        │  📥 Recibe comando realtime│
│  └────────┬─────────┘        │  ↩ actualización status  │
└───────────┼───────────────────┘──────────────────────────┘
            │ "abre Chrome en mi PC"
            ▼
   device_commands (Supabase)
     status: PENDING → COMPLETED (+ response_text)
```

**BYOK (Bring Your Own Key):** la app **no usa claves del desarrollador**. Cada usuario ingresa sus propias API Keys gratuitas en la pantalla de configuración. El **LLM Router** rota automáticamente entre proveedores (Groq, Gemini, OpenRouter, Cerebras, Mistral) ante errores `429/503/timeout` sin interrumpir al usuario.

## Estructura del monorepo

```
.
├── README.md
├── .github/workflows/
│   └── build-windows.yml          # Compila jarvis-windows.exe y lo sube a Releases
├── android-app/                   # Proyecto Android Studio (Kotlin + Compose)
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   ├── gradle/wrapper/            # Gradle Wrapper (8.7)
│   └── app/
│       ├── build.gradle.kts
│       └── src/main/
│           ├── AndroidManifest.xml
│           └── java/com/jarvis/assistant/
│               ├── llm/           # Router BYOK + proveedores + function calling
│               └── security/      # EncryptedSharedPreferences
├── windows-agent/                 # Agente Windows (Python → .exe)
│   ├── jarvis_windows.py          # Entrada de la app (PyInstaller)
│   ├── requirements.txt
│   ├── build_exe.bat              # Compila el .exe localmente
│   ├── .env.example
│   └── jarvis/
│       ├── llm/                   # Router BYOK (Python)
│       ├── commands.py            # Contract de comandos (local/remoto)
│       ├── config.py              # Configuración (env / .env)
│       └── secrets.py             # Almacenamiento seguro (keyring/cifrado)
└── supabase-schema/
    ├── README.md
    └── schema.sql                 # Tablas + políticas RLS + Realtime
```

## Prerrequisitos

| Componente | Requerimiento |
| --- | --- |
| Android | Android Studio (Hedgehog+), JDK 17, Gradle 8.7 (wrapper incluido) |
| Windows | Python 3.11+, PyInstaller |
| Supabase | Cuenta gratuita con proyecto creado (Auth + Realtime) |
| Proveedores LLM | 1 o más claves gratuitas: [Groq](https://console.groq.com/keys), [Google AI Studio](https://aistudio.google.com/apikey), [OpenRouter](https://openrouter.ai/keys), [Cerebras](https://inference.cerebras.ai/api-keys), [Mistral](https://console.mistral.ai/api-keys) |

## 1. Configurar Supabase

1. Crea un proyecto en [supabase.com](https://supabase.com) (canal **free** incluye Auth, Realtime y Postgres).
2. Aplica el esquema: **SQL Editor → `supabase-schema/schema.sql`** (es idempotente).
3. Copia la **URL** y la **anon key** del proyecto (`Project Settings → API`).
4. (Opcional) Define la contraseña de Postgres en la misma pantalla si necesitas acceso directo.

> El esquema activa **Row Level Security (RLS)**: cada usuario solo ve y crea sus propios dispositivos y comandos.

## 2. Android app

1. `git clone` / `git pull` y abre la carpeta **`/android-app`** directamente en Android Studio.
2. (Primer arranque) Android Studio detecta el wrapper y descarga Gradle 8.7 automáticamente.
3. En la **pantalla de configuración** de la app (Build Variant `debug` para probar), ingresa tus API Keys. Se guardan en `EncryptedSharedPreferences` (cifrado AES-256).
4. Para Play Store: `Build → Generate Signed App Bundle` (necesitas un certificado de firma propio).

## 3. Windows agent

```bat
cd windows-agent
copy .env.example .env       :: edita SUPABASE_URL / SUPABASE_ANON_KEY
python -m venv .venv
call .venv\Scripts\activate
pip install -r requirements.txt
jarvis_windows.exe           :: o: python jarvis_windows.py
```

- Se instala en la **bandeja del sistema** (System Tray). Abre la **ventana de configuración** para ingresar tus API Keys y tu código de vinculación.
- Compila el `.exe`: `build_exe.bat` → genera `dist\jarvis-windows.exe`.

## 4. Emparejar dispositivos (un solo sistema)

1. En Android: inicia sesión con tu cuenta de Supabase (o usa el código de vinculación).
2. En Windows: inicia sesión con la **misma cuenta** (o el mismo código).
3. Ambos dispositivos quedan registrados bajo tu `user_id` en la tabla `devices`.
4. Di en Android: *"Jarvis, abre YouTube en mi computadora"* → el LLM detecta `target_device=WINDOWS`, Android inserta en `device_commands`, el agente Windows (suscrito por WebSocket a Supabase Realtime) recibe la orden al instante, ejecuta y actualiza `status=COMPLETED` con `response_text`; Android lee la confirmación y la reproduce por voz.

## Privacidad y seguridad

- **Sin claves del desarrollador:** la app solo usa las claves que **el usuario** introduce localmente. Nunca se envían claves a ningún servidor central.
- **Cifrado local:** Android usa `EncryptedSharedPreferences`; Windows usa `keyring` (o archivo cifrado con `cryptography` como respaldo).
- **RLS estricta:** en Supabase solo el propio usuario accede a sus dispositivos/comandos.
- **Enunciado honesto:** el agente Windows ejecuta comandos **en la PC del usuario**. Documenta claramente que el usuario debe consentir las acciones (ej. apagar la PC) y que no debe compartir la app con alguien que no controla la máquina.

## Distribución

- **Android:** Play Store (AAB firmado por ti).
- **Windows:** etiquetas `vX.Y.Z` en GitHub → workflow **`build-windows.yml`** compila `jarvis-windows.exe` y lo sube automáticamente a **GitHub Releases**.

## Roadmap / fases

1. ✅ **Base:** monorepo, esquema Supabase + RLS, LLM Router BYOK (Kotlin + Python) con rotación.
2. ⬜ Windows agent completo: tray, hotkey, `edge-tts`, acciones locales (pyautogui, volumen, multimedia, apagar PC), Supabase Realtime.
3. ⬜ Android app completo: voz (SpeechRecifier/Whisper via Groq), TTS, acciones locales, pantalla de configuración, flujo de comandos remotos.
4. ⬜ Workflow GitHub Actions + guía de Releases.

## Licencia

MIT (ver `LICENSE` cuando se añada). Este proyecto es una **arquitectura de ejemplo**: el usuario final debe leer y consentir el uso del agente local en su propia máquina.
