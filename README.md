# JARVIS — Asistente de voz multiplataforma (Android + Windows)

Un único sistema, dos dispositivos. Hablas desde el móvil y tu PC ejecuta la orden en tiempo real.

```
┌─────────────────┐        Supabase (Auth + Realtime)        ┌──────────────────┐
│  Android App    │ ── INSERT device_commands ─────────────► │  PostgreSQL      │
│  Kotlin/Compose │ ◄── UPDATE status=COMPLETED ──────────── │  Tabla: devices  │
│  STT + TTS (es) │        WebSocket postgres_changes       │  Tabla: device_  │
└────────┬────────┘                                          │  commands        │
         │                                                   └────────┬─────────┘
         │ LLM Router BYOK (Groq/Gemini/OpenRouter/                │
         │ Cerebras/Mistral, fallback 429/503/timeout)              │ WebSocket
         ▼                                                          ▼
   Acción local Android                              ┌──────────────────┐
   (abrir app, alarma,                               │  Windows Agent   │
    llamada, mapas, SMS)                             │  Python + Tray   │
                                                   │  edge-tts + STT  │
                                                   │  pyautogui, etc. │
                                                   └──────────────────┘
```

## Estructura del monorepo

```
/
├── android-app/            # Kotlin + Jetpack Compose (Android Studio)
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   ├── gradle/libs.versions.toml
│   └── app/src/main/...
├── windows-agent/          # Python (PyInstaller → .exe)
│   ├── main.py             # Entrada: bandeja del sistema + bucle de voz
│   ├── llm_router.py       # Router BYOK con fallback automático
│   ├── supabase_client.py  # Realtime WebSocket + polling de respaldo
│   ├── actions.py          # Acciones locales de Windows
│   ├── voice.py            # edge-tts + SpeechRecognition
│   ├── config_store.py     # keyring / archivo cifrado local
│   ├── gui_config.py       # Ventana de configuración (tkinter)
│   ├── tray_app.py         # Icono en bandeja del sistema
│   ├── requirements.txt
│   ├── jarvis.spec         # PyInstaller
│   └── build_exe.bat       # Compila el .exe en Windows
├── supabase-schema/
│   ├── schema.sql          # Tablas + RLS + Realtime
│   └── README.md
├── .github/workflows/
│   ├── build-windows.yml   # Compila jarvis-windows.exe en cada tag v*
│   └── build-android.yml   # Compila APK/AAB en cada push
└── README.md               # Este archivo
```

## Flujo de una orden remota

1. Usuario dice en Android: *"Jarvis, abre YouTube en mi computadora"*.
2. El LLM Router (BYOK) devuelve JSON estructurado:
   ```json
   {
     "target_device": "WINDOWS",
     "command_type": "OPEN_URL",
     "payload": {"url": "https://youtube.com"},
     "spoken_response": "Abriendo YouTube en tu computadora",
     "confidence": 0.95
   }
   ```
3. Android inserta el registro en `device_commands` (Supabase REST).
4. Windows, suscrito vía WebSocket a Supabase Realtime (`postgres_changes` sobre `device_commands`), recibe el evento al instante.
5. Windows ejecuta la acción y hace `UPDATE status='COMPLETED', response_text='...'`.
6. Android detecta el cambio (WebSocket/polling) y lo reproduce por TTS.

## 1. Configurar Supabase (una sola vez)

1. Crea un proyecto en [supabase.com](https://supabase.com) (plan gratuito).
2. Ve a **SQL Editor** y pega el contenido de [`supabase-schema/schema.sql`](supabase-schema/schema.sql). Ejecuta.
3. Ve a **Authentication → Users → Add user** y crea tu usuario con email y contraseña.
   Ese mismo par se usa para iniciar sesión en Android y en Windows: RLS exige un
   usuario autenticado real, la `anon key` sola no basta.
4. Copia de **Project Settings → API**:
   - `Project URL` → ej. `https://abcdefgh.supabase.co`
   - `anon public` key
   - `service_role` key (**solo para scripts/admin, NUNCA en la app móvil**)
5. En **Database → Replication**, verifica que `device_commands` y `devices` estén habilitados para Realtime (el `schema.sql` ya los agrega a la publicación `supabase_realtime`).

> **No hace falta copiar el `user_id`**: ambos clientes lo obtienen del login.

> **Privacidad / BYOK:** las API keys de los LLMs **nunca** se guardan en Supabase. Cada usuario las ingresa en su propio dispositivo y se almacenan localmente cifradas (`EncryptedSharedPreferences` en Android, `keyring`/archivo cifrado en Windows). Supabase solo guarda comandos y dispositivos, aislados por `user_id` con RLS.

## 2. Windows Agent

Requisitos: Python 3.11+ en Windows.

```bat
cd windows-agent
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy config.example.json config.json
python main.py --login   :: abre la ventana de configuración
python main.py
```

En la ventana de configuración pegas la URL y anon key de Supabase, el
correo y contraseña de tu usuario, y tus API keys gratuitas. La contraseña y
las keys se guardan en el Administrador de credenciales de Windows.

Aparece el icono de JARVIS en la bandeja del sistema. Doble clic (o clic derecho → *Configuración*) la reabre.

### Compilar el `.exe`

```bat
cd windows-agent
build_exe.bat
:: genera dist\jarvis-windows.exe (un solo archivo, sin consola)
```

O con PyInstaller directamente: `pyinstaller jarvis.spec`

### GitHub Releases (automático)

Al crear un tag `v1.0.0` (`git tag v1.0.0 && git push origin v1.0.0`), el workflow [`build-windows.yml`](.github/workflows/build-windows.yml) compila en `windows-latest` y publica `jarvis-windows.exe` en **Releases**. También puedes lanzarlo manualmente desde **Actions → Build Windows EXE → Run workflow**.

## 3. Android App

Requisitos: Android Studio (Koala o superior, JDK 17).

1. Abre Android Studio → **Open** → selecciona la carpeta `android-app/` (no la raíz del repo).
2. Espera la sincronización de Gradle (la primera vez descarga dependencias).
3. Conecta un dispositivo con **Depuración USB** activada o usa un emulador, y pulsa **Run ▶**.
4. En la app: **Ajustes** → pega `Project URL`, `anon key`, tu correo y contraseña de Supabase, y tus API keys gratuitas. Usa **Probar conexión** y guarda.

> Si Android Studio pide generar el *Gradle Wrapper* (falta `gradle-wrapper.jar`), acepta: lo genera con la versión declarada en `gradle/wrapper/gradle-wrapper.properties` (Gradle 8.9).

### Permisos y Google Play Store

Declarados en `AndroidManifest.xml` de forma mínima y justificada:
`RECORD_AUDIO`, `INTERNET`, `ACCESS_NETWORK_STATE`, `POST_NOTIFICATIONS` (Android 13+), `SET_ALARM`.

- Llamadas y SMS usan **intents** (`ACTION_DIAL`, `ACTION_SENDTO`) en lugar de permisos directos `CALL_PHONE`/`SEND_SMS`, para evitar el rechazo de Play Store por permisos sensibles. Si necesitas llamada directa, declara el permiso y completa el formulario de *Sensitive Permissions* de Play Console.
- Para publicar: **Build → Generate Signed Bundle/APK → Android App Bundle (.aab)**, firma con tu keystore y sube a Play Console. La app no recopila datos personales: las claves BYOK quedan en el dispositivo.

## 4. Conseguir API keys gratuitas (BYOK)

Cada usuario usa las suyas. El router prueba los proveedores en el orden configurado y salta al siguiente ante `429`, `503` o timeout.

| Proveedor | Dónde sacar la key gratuita | Modelo por defecto |
|---|---|---|
| Groq | [console.groq.com](https://console.groq.com) | `llama-3.3-70b-versatile` |
| Google AI Studio (Gemini) | [aistudio.google.com](https://aistudio.google.com/apikey) | `gemini-2.0-flash` |
| OpenRouter | [openrouter.ai](https://openrouter.ai/keys) | `meta-llama/llama-3.3-70b-instruct:free` |
| Cerebras | [cloud.cerebras.ai](https://cloud.cerebras.ai) | `llama-3.3-70b` |
| Mistral | [console.mistral.ai](https://console.mistral.ai) | `mistral-small-latest` |

Basta **una** key activa para que JARVIS funcione; con varias, la rotación es automática.

## 5. Seguridad

- `SHUTDOWN` / `RESTART` en Windows exigen confirmación explícita (`payload.confirm = true`). Sin ella, el agente responde pidiendo confirmación y **no** apaga nada.
- Nunca subas `config.json`, `local.properties` ni keystores al repo (ya están en `.gitignore`).
- La `service_role` key de Supabase jamás va en el móvil ni en el `.exe` público: solo la `anon key` + RLS.

## Roadmap

- [ ] Wake-word local ("Hey Jarvis") con Porcupine/openWakeWord
- [ ] Whisper vía Groq como STT alternativo (mejor en ruido)
- [ ] Historial de comandos en la app Android
- [ ] Emparejamiento por código QR (en vez de pegar `user_id`)
- [ ] Notificaciones push (FCM) cuando Windows completa una orden
