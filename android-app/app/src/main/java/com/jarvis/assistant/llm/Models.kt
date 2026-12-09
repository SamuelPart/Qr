package com.jarvis.assistant.llm

/**
 * Modelos de conversación para el LLM Router BYOK (Android).
 * Compartidos con el contrato de comandos (local/remoto) del agente Windows.
 */

data class ChatMessage(
    val role: String,                    // system | user | assistant | tool
    val content: String? = null,
    val toolCallId: String? = null,
    val toolCalls: List<ToolCall>? = null,
)

data class ToolCall(
    val id: String,
    val function: FunctionCall,
)

data class FunctionCall(
    val name: String,
    val arguments: String,               // JSON string
)

/** Especificación de una función que el modelo puede invocar (function calling). */
data class ToolSpec(
    val name: String,
    val description: String,
    val parameters: JsonObject,
)

/** Resultado de una llamada al router. */
data class ChatResult(
    val text: String,
    val provider: String,
    val model: String,
    val toolCalls: List<ToolCall> = emptyList(),
    val usage: JsonObject = JsonObject(),
)

/** Objeto JSON mínimo (sin dependencias externas). */
class JsonObject(private val map: MutableMap<String, Any?> = mutableMapOf()) {

    constructor(pairs: List<Pair<String, Any?>>) : this(pairs.associateTo(mutableMapOf()) { it.first to it.second })

    fun put(key: String, value: Any?) { map[key] = value }
    fun get(key: String): Any? = map[key]
    fun keys(): Set<String> = map.keys
    fun isEmpty(): Boolean = map.isEmpty()

    fun toJson(): String = buildString {
        append('{')
        var first = true
        for ((k, v) in map) {
            if (!first) append(',')
            first = false
            append("\"").append(k).append("\": ")
            append(toJsonValue(v))
        }
        append('}')
    }

    private fun toJsonValue(v: Any?): String = when (v) {
        null -> "null"
        is String -> "\"${v.replace("\\", "\\\\").replace("\"", "\\\"")}\""
        is Boolean -> v.toString()
        is Number -> v.toString()
        is Map<*, *> -> {
            buildString {
                append('{')
                var first = true
                for ((k, val) in v) {
                    if (!first) append(',')
                    first = false
                    append("\"$k\": ").append(toJsonValue(val))
                }
                append('}')
            }
        }
        is List<*> -> {
            buildString {
                append('[')
                var first = true
                for (item in v) {
                    if (!first) append(',')
                    first = false
                    append(toJsonValue(item))
                }
                append(']')
            }
        }
        else -> "null"
    }
}
