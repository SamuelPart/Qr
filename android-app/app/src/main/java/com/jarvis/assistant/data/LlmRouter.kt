package com.jarvis.assistant.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.util.concurrent.TimeUnit

/**
 * Router BYOK con rotación automática.
 *
 * Prueba cada proveedor activo en orden; ante 429 / 503 / timeout / 5xx
 * pasa al siguiente sin molestar al usuario. El último recurso siempre
 * es una respuesta local de conversación.
 */
class LlmRouter(
    private val prefs: AppPreferences,
    private val client: OkHttpClient = defaultClient(),
) {

    suspend fun route(userText: String): CommandDecision = withContext(Dispatchers.IO) {
        val providers = prefs.loadProviders().filter { it.isUsable() }
        if (providers.isEmpty()) {
            return@withContext fallback(
                "Aún no configuraste ninguna API key. Abre Ajustes y agrega al menos una key gratuita, por ejemplo de Groq."
            )
        }

        for (provider in providers) {
            val raw = runCatching { call(provider, userText) }.getOrNull()
            if (raw != null) {
                parse(raw)?.let { return@withContext it }
            }
            // fallo o respuesta inválida -> siguiente proveedor
        }

        fallback(
            "No pude conectar con ningún proveedor ahora mismo. Revisa tu conexión o tus API keys en Ajustes."
        )
    }

    /** Texto libre para conversación (sin JSON), usado como último recurso. */
    private fun fallback(message: String) = CommandDecision(
        targetDevice = "NONE",
        commandType = "CHAT",
        payload = JsonObject(emptyMap()),
        spokenResponse = message,
        confidence = 0.0,
    )

    private fun parse(raw: String): CommandDecision? = runCatching {
        val cleaned = raw.trim()
            .removePrefix("```json").removePrefix("```")
            .removeSuffix("```")
            .trim()
        val obj = JSON.parseToJsonElement(cleaned).jsonObject
        CommandDecision(
            targetDevice = obj["target_device"]?.jsonPrimitive?.content ?: "NONE",
            commandType = obj["command_type"]?.jsonPrimitive?.content ?: "CHAT",
            payload = obj["payload"]?.jsonObject ?: JsonObject(emptyMap()),
            spokenResponse = obj["spoken_response"]?.jsonPrimitive?.content ?: "Entendido.",
            confidence = obj["confidence"]?.jsonPrimitive?.content?.toDoubleOrNull() ?: 0.5,
        )
    }.getOrNull()

    private fun call(provider: LlmProvider, userText: String): String =
        if (provider.name == "gemini") callGemini(provider, userText)
        else callOpenAiCompatible(provider, userText)

    private fun callOpenAiCompatible(provider: LlmProvider, userText: String): String {
        val url = when (provider.name) {
            "groq" -> "https://api.groq.com/openai/v1/chat/completions"
            "openrouter" -> "https://openrouter.ai/api/v1/chat/completions"
            "cerebras" -> "https://api.cerebras.ai/v1/chat/completions"
            "mistral" -> "https://api.mistral.ai/v1/chat/completions"
            else -> error("Proveedor desconocido: ${provider.name}")
        }
        val body = buildJsonObject {
            put("model", provider.model)
            put("temperature", 0.2)
            put("messages", kotlinx.serialization.json.buildJsonArray {
                add(buildJsonObject {
                    put("role", "system"); put("content", SYSTEM_PROMPT)
                })
                add(buildJsonObject {
                    put("role", "user"); put("content", userText)
                })
            })
        }
        val request = Request.Builder()
            .url(url)
            .addHeader("Authorization", "Bearer ${provider.apiKey}")
            .addHeader("Content-Type", "application/json")
            .post(body.toString().toRequestBody(JSON_MEDIA))
            .build()

        client.newCall(request).execute().use { response ->
            if (!response.isSuccessful) error("HTTP ${response.code}")
            val text = response.body?.string().orEmpty()
            val root = JSON.parseToJsonElement(text).jsonObject
            return root["choices"]?.jsonArray?.firstOrNull()
                ?.jsonObject?.get("message")?.jsonObject
                ?.get("content")?.jsonPrimitive?.content
                ?: error("Respuesta vacía")
        }
    }

    private fun callGemini(provider: LlmProvider, userText: String): String {
        val url = "https://generativelanguage.googleapis.com/v1beta/models/" +
            "${provider.model}:generateContent?key=${provider.apiKey}"
        val body = buildJsonObject {
            put("system_instruction", buildJsonObject {
                put("parts", kotlinx.serialization.json.buildJsonArray {
                    add(buildJsonObject { put("text", SYSTEM_PROMPT) })
                })
            })
            put("contents", kotlinx.serialization.json.buildJsonArray {
                add(buildJsonObject {
                    put("parts", kotlinx.serialization.json.buildJsonArray {
                        add(buildJsonObject { put("text", userText) })
                    })
                })
            })
            put("generationConfig", buildJsonObject {
                put("temperature", 0.2)
                put("responseMimeType", "application/json")
            })
        }
        val request = Request.Builder()
            .url(url)
            .addHeader("Content-Type", "application/json")
            .post(body.toString().toRequestBody(JSON_MEDIA))
            .build()

        client.newCall(request).execute().use { response ->
            if (!response.isSuccessful) error("HTTP ${response.code}")
            val text = response.body?.string().orEmpty()
            val root = JSON.parseToJsonElement(text).jsonObject
            return root["candidates"]?.jsonArray?.firstOrNull()
                ?.jsonObject?.get("content")?.jsonObject
                ?.get("parts")?.jsonArray?.firstOrNull()
                ?.jsonObject?.get("text")?.jsonPrimitive?.content
                ?: error("Respuesta vacía")
        }
    }

    companion object {
        private val JSON = Json { ignoreUnknownKeys = true; isLenient = true }
        private val JSON_MEDIA = "application/json; charset=utf-8".toMediaType()

        const val SYSTEM_PROMPT = """Eres JARVIS, un asistente de voz en español.
Responde SOLO con JSON válido (sin markdown) con esta forma:
{"target_device":"ANDROID|WINDOWS|NONE","command_type":"OPEN_URL|OPEN_APP|TYPE_TEXT|SHUTDOWN|RESTART|LOCK|SET_VOLUME|MEDIA_CONTROL|SYSTEM_STATUS|CALL|SEND_SMS|MAPS|SET_ALARM|CHAT|UNKNOWN","payload":{},"spoken_response":"...","confidence":0.0}
Reglas:
- Orden para la PC (abrir web/programa ahí, escribir, volumen, apagar): target_device=WINDOWS.
- Orden para el celular (alarma, llamada, mapas, SMS, abrir app): target_device=ANDROID.
- Conversación normal: target_device=NONE, command_type=CHAT.
- OPEN_URL: {"url":"https://..."}; OPEN_APP: {"app":"..."}; TYPE_TEXT: {"text":"..."};
  SET_VOLUME: {"level":0-100}; MEDIA_CONTROL: {"action":"play|pause|next|previous|mute|unmute"};
  CALL: {"number":"..."}; SEND_SMS: {"number":"...","message":"..."}; MAPS: {"query":"..."};
  SET_ALARM: {"hour":7,"minute":30,"label":"..."}.
- spoken_response siempre en español y breve."""

        fun defaultClient(): OkHttpClient = OkHttpClient.Builder()
            .connectTimeout(12, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .callTimeout(40, TimeUnit.SECONDS)
            .build()
    }
}
