# ProGuard rules — JARVIS

# Proteger las API keys BYOK (no se mantienen en el release minificado
# de forma incorrecta).
-keep class com.jarvis.assistant.security.** { *; }

# Mantén las clases del router para reflection seguro (JSON).
-keep class com.jarvis.assistant.llm.** { *; }

# OkHttp / Kotlin coroutines
-dontwarn okhttp3.**
-dontwarn okio.**
-dontwarn org.conscrypt.**
