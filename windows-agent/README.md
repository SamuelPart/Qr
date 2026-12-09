# JARVIS — Windows Agent (Python)

Agente que vive en la bandeja del sistema, escucha por voz y ejecuta acciones
en la PC. Recibe órdenes remotas desde Android vía Supabase Realtime.

## Instalación (desarrollo)

```bat
cd windows-agent
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy config.example.json config.json
python main.py --login
```

`--login` abre la ventana de configuración, donde pegas:

- `Supabase Project URL` y `anon key`
- **correo y contraseña** del usuario creado en Supabase Auth
- nombre del equipo
- tus API keys gratuitas (Groq, Gemini, OpenRouter, Cerebras, Mistral)

La contraseña y las API keys se guardan en el **Administrador de
credenciales de Windows** (keyring) o, si no está disponible, en
`.jarvis_secrets.enc` cifrado. Nunca van a Supabase.

Después:

```bat
python main.py            :: icono en la bandeja del sistema
python main.py --headless :: consola (sin bandeja)
```

## Uso

- **Escuchar ahora**: activa el micrófono (STT es-ES) y enruta la orden.
- **Configuración**: abre la ventana para cambiar credenciales o keys.
- **Salir**: cierra el agente.
- Acciones locales: abrir URLs/apps, escribir texto (`pyautogui`), volumen
  (`pycaw` con respaldo por teclas), multimedia, bloquear,
  apagar/reiniciar (solo con confirmación) y estado del sistema.

## Compilar el `.exe`

```bat
build_exe.bat
:: -> dist\jarvis-windows.exe
```

En GitHub Actions se compila al crear un tag `v*`
(ver [`../.github/workflows/build-windows.yml`](../.github/workflows/build-windows.yml))
y se publica en Releases. En la primera ejecución del `.exe`, Windows puede
mostrar un aviso de SmartScreen (el binario no está firmado); acepta
"Ejecutar de todos modos".
