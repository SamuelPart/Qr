# JARVIS — Android (Kotlin + Jetpack Compose)

Asistente de voz con STT/TTS en español, motor LLM BYOK con rotación
automática y control remoto de la PC vía Supabase.

## Abrir en Android Studio

1. Android Studio → **File → Open** → selecciona la carpeta `android-app/`.
2. Si pide generar el Gradle wrapper, acepta (**Generate Gradle Wrapper**).
   El repo no versiona `gradle-wrapper.jar` (binario); el CI lo genera con
   `gradle wrapper --gradle-version 8.9`.
3. Sincroniza y ejecuta en un dispositivo/emulador con **API 26+**.

```bash
cd android-app
./gradlew assembleDebug     # APK debug
./gradlew bundleRelease     # AAB para Play Store
```

## Primer uso

1. Abre **Ajustes** en la app.
2. Pega `Project URL`, `anon key` y tu `user_id` de Supabase.
3. Pega al menos una API key gratuita (Groq, Gemini, OpenRouter, Cerebras, Mistral).
   Se guardan cifradas con `EncryptedSharedPreferences` y **nunca** van a Supabase.
4. Vuelve y toca el orbe para hablar.

## Estructura

```
app/src/main/java/com/jarvis/assistant/
├── MainActivity.kt          # entrada + permisos de micrófono
├── actions/AndroidActions.kt# alarmas, llamadas, SMS, mapas, abrir apps
├── data/
│   ├── AppPreferences.kt    # EncryptedSharedPreferences (BYOK)
│   ├── LlmRouter.kt         # rotación de proveedores
│   ├── Models.kt            # contrato de comandos + catálogo
│   └── SupabaseRepository.kt# insertar orden y esperar respuesta
├── ui/                      # Compose: orbe, chat, ajustes
└── voice/VoiceEngine.kt     # SpeechRecognizer + TextToSpeech
```

## Permisos (Play Store)

Solo `INTERNET`, `ACCESS_NETWORK_STATE`, `RECORD_AUDIO`, `SET_ALARM` y
`POST_NOTIFICATIONS`. Llamadas y SMS usan intents (`ACTION_DIAL`,
`ACTION_SENDTO`) para no requerir `CALL_PHONE` / `SEND_SMS`.

## Publicar en Google Play

1. En Android Studio: **Build → Generate Signed App Bundle**.
2. Crea/usa tu keystore (no lo subas al repo: está en `.gitignore`).
3. Sube el `.aab` a Play Console.
