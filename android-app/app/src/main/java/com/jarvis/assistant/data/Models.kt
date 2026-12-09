package com.jarvis.assistant.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

/** Decisión única que devuelve cualquier proveedor LLM (contrato compartido con Windows). */
@Serializable
data class CommandDecision(
    @SerialName("target_device") val targetDevice: String = "NONE",
    @SerialName("command_type") val commandType: String = "CHAT",
    val payload: JsonObject = JsonObject(emptyMap()),
    @SerialName("spoken_response") val spokenResponse: String = "Entendido.",
    val confidence: Double = 0.5,
) {
    val isRemote: Boolean get() = targetDevice.equals("WINDOWS", ignoreCase = true)
    val isChat: Boolean get() = targetDevice.equals("NONE", ignoreCase = true)
}

/** Fila de `device_commands` (Supabase). */
@Serializable
data class DeviceCommand(
    val id: String? = null,
    @SerialName("user_id") val userId: String? = null,
    @SerialName("source_device") val sourceDevice: String = "ANDROID",
    @SerialName("target_device") val targetDevice: String = "WINDOWS",
    @SerialName("command_type") val commandType: String,
    @SerialName("payload_json") val payloadJson: JsonObject = JsonObject(emptyMap()),
    val status: String = "PENDING",
    @SerialName("response_text") val responseText: String? = null,
    @SerialName("error_text") val errorText: String? = null,
)

/** Proveedor BYOK configurado por el usuario. */
data class LlmProvider(
    val name: String,
    val apiKey: String,
    val model: String,
    val enabled: Boolean = true,
) {
    fun isUsable(): Boolean = enabled && apiKey.isNotBlank()
}

object ProviderCatalog {
    val defaults = listOf(
        LlmProvider("groq", "", "llama-3.3-70b-versatile"),
        LlmProvider("gemini", "", "gemini-2.0-flash"),
        LlmProvider("openrouter", "", "meta-llama/llama-3.3-70b-instruct:free"),
        LlmProvider("cerebras", "", "llama-3.3-70b"),
        LlmProvider("mistral", "", "mistral-small-latest"),
    )

    fun displayName(name: String): String = when (name) {
        "groq" -> "Groq"
        "gemini" -> "Google AI Studio (Gemini)"
        "openrouter" -> "OpenRouter"
        "cerebras" -> "Cerebras"
        "mistral" -> "Mistral"
        else -> name
    }
}
