package com.jarvis.assistant.llm

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.TimeUnit

/**
 * LLM Router BYOK (Android) — rotación automática entre proveedores.
 *
 * - El usuario ingresa sus API keys gratuitas en la pantalla de configuración
 *   (se guardan en [com.jarvis.assistant.security.SecretStore]).
 * - Si un proveedor responde 429/503/timeout, rota al siguiente SIN
 *   interrumpir al usuario.
 * - Soporta Function Calling / JSON estructurado para decidir si una
 *   petición se ejecuta localmente o se envía al dispositivo remoto.
 */
class LLMRouter(
    private val client: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(30, TimeUnit.SECONDS)
        .readTimeout(90, TimeUnit.SECONDS)
        .build(),
) {

    private var keys: Map<String, String> = emptyMap()
    private var order: List<String> = emptyList()

    /** keys: providerId -> apiKey. order: prioridad de rotación. */
    fun withKeys(
        keys: Map<String, String>,
        order: List<String> = ProviderCatalog.DEFAULT_ORDER,
    ): LLMRouter {
        this.keys = keys.filterKeys { ProviderCatalog.byId(it) != null }
        this.order = order.filter { it in keys }
        return this
    }

    val availableProviders: List<String>
        get() = order.toList()

    /**
     * Envía la conversación y devuelve la respuesta.
     * En error retryable rota al siguiente proveedor.
     */
    suspend fun chat(
        messages: List<ChatMessage>,
        tools: List<ToolSpec>? = null,
        jsonMode: Boolean = false,
        model: String? = null,
    ): ChatResult = withContext(Dispatchers.IO) {
        if (order.isEmpty()) {
            throw LLMException("router", 0, "No hay API keys configuradas (BYOK)")
        }
        var lastError: LLMException? = null
        for (providerId in order) {
            try {
                return@withContext callProvider(providerId, messages, tools, jsonMode, model)
            } catch (e: LLMException) {
                lastError = e
                if (!e.retryable) throw e   // error de auth/formato: no rota
                // retryable: sigue al siguiente proveedor
            }
        }
        throw LLMException("router", 0, "Todos los proveedores fallaron: $lastError")
    }

    private fun callProvider(
        providerId: String,
        messages: List<ChatMessage>,
        tools: List<ToolSpec>?,
        jsonMode: Boolean,
        model: String?,
    ): ChatResult {
        val config = ProviderCatalog.byId(providerId)
            ?: throw LLMException(providerId, 0, "Proveedor no conocido")
        val apiKey = keys[providerId]
            ?: throw LLMException(providerId, 401, "Sin API key para $providerId")

        val body = JSONObject()
        body.put("model", model ?: config.defaultModel)
        body.put("temperature", 0.3)

        val msgArray = JSONArray()
        for (m in messages) {
            val obj = JSONObject()
            obj.put("role", m.role)
            if (m.content != null) obj.put("content", m.content)
            if (m.toolCallId != null) obj.put("tool_call_id", m.toolCallId)
            if (m.toolCalls != null && m.toolCalls.isNotEmpty()) {
                val tcs = JSONArray()
                for (tc in m.toolCalls) {
                    val tco = JSONObject()
                    tco.put("id", tc.id)
                    val fco = JSONObject()
                    fco.put("name", tc.function.name)
                    fco.put("arguments", tc.function.arguments)
                    tco.put("function", fco)
                    tcs.put(tco)
                }
                obj.put("tool_calls", tcs)
            }
            msgArray.put(obj)
        }
        body.put("messages", msgArray)

        if (!tools.isNullOrEmpty()) {
            val toolArray = JSONArray()
            for (t in tools) {
                val tObj = JSONObject()
                tObj.put("type", "function")
                val fnObj = JSONObject()
                fnObj.put("name", t.name)
                fnObj.put("description", t.description)
                fnObj.put("parameters", JSONObject(t.parameters.toJson()))
                tObj.put("function", fnObj)
                toolArray.put(tObj)
            }
            body.put("tools", toolArray)
            body.put("tool_choice", "auto")
        }
        if (jsonMode) {
            val rf = JSONObject()
            rf.put("type", "json_object")
            body.put("response_format", rf)
        }

        val request = Request.Builder()
            .url(config.baseUrl)
            .addHeader("Authorization", "Bearer $apiKey")
            .addHeader("Content-Type", "application/json")
            .post(body.toString().toRequestBody("application/json".toMediaType()))
            .build()

        try {
            client.newCall(request).execute().use { resp ->
                if (!resp.isSuccessful) {
                    val errBody = resp.body?.string()?.take(300) ?: ""
                    throw LLMException(providerId, resp.code, errBody)
                }
                val data = JSONObject(resp.body?.string() ?: "{}")
                val choices = data.optJSONArray("choices")
                if (choices == null || choices.length() == 0) {
                    throw LLMException(providerId, 502, "Respuesta sin choices")
                }
                val msg = choices.getJSONObject(0).optJSONObject("message") ?: JSONObject()
                val text = msg.optString("content", "")
                val toolCalls = parseToolCalls(msg.optJSONArray("tool_calls"))
                val usage = data.optJSONObject("usage") ?: JSONObject()
                return ChatResult(
                    text = text,
                    provider = providerId,
                    model = data.optString("model", config.defaultModel),
                    toolCalls = toolCalls,
                    usage = JsonObject(usage.keys().toList().map { it to usage.get(it) }),
                )
            }
        } catch (e: LLMException) {
            throw e
        } catch (e: IOException) {
            throw LLMException(providerId, 504, "timeout/error de red: ${e.message}")
        }
    }

    private fun parseToolCalls(array: JSONArray?): List<ToolCall> {
        if (array == null) return emptyList()
        return (0 until array.length()).map {
            val o = array.getJSONObject(it)
            ToolCall(
                id = o.optString("id", "call_$it"),
                function = FunctionCall(
                    name = o.optJSONObject("function").optString("name", ""),
                    arguments = o.optJSONObject("function").optString("arguments", "{}"),
                ),
            )
        }
    }

    /**
     * Con Function Calling decide si la petición es local o remota.
     * Devuelve un JSON con: decision, target_device, command_type, payload.
     */
    suspend fun decideCommand(userText: String): JSONObject {
        val messages = listOf(
            ChatMessage(
                role = "system",
                content = "Eres el orquestador de JARVIS. Analiza la petición y decide " +
                    "si se ejecuta LOCALMENTE o se envía al OTRO dispositivo. " +
                    "Responde SOLO con JSON estructurado.",
            ),
            ChatMessage(role = "user", content = userText),
        )
        val tools = listOf(
            ToolSpec(
                name = "execute_local_action",
                description = "Ejecutar una acción en el dispositivo actual (abrir app, " +
                    "volumen, multimedia, escribir texto, apagar, etc.).",
                parameters = JsonObject(
                    listOf(
                        "type" to "object",
                        "properties" to JsonObject(
                            listOf(
                                "action" to JsonObject(
                                    listOf(
                                        "type" to "string",
                                        "enum" to listOf(
                                            "OPEN_APP", "OPEN_URL", "WRITE_TEXT",
                                            "VOLUME", "MEDIA_CONTROL", "SYSTEM_POWER",
                                            "NOTIFY", "OTHER",
                                        ),
                                    ),
                                ),
                                "payload" to JsonObject(listOf("type" to "object")),
                            ),
                        ),
                        "required" to listOf("action", "payload"),
                    ),
                ),
            ),
            ToolSpec(
                name = "send_remote_command",
                description = "Enviar un comando al otro dispositivo del usuario " +
                    "(Android o Windows) a través de Supabase.",
                parameters = JsonObject(
                    listOf(
                        "type" to "object",
                        "properties" to JsonObject(
                            listOf(
                                "target_device" to JsonObject(
                                    listOf(
                                        "type" to "string",
                                        "enum" to listOf("ANDROID", "WINDOWS"),
                                    ),
                                ),
                                "command_type" to JsonObject(
                                    listOf(
                                        "type" to "string",
                                        "enum" to listOf(
                                            "OPEN_URL", "OPEN_APP", "WRITE_TEXT",
                                            "SYSTEM_POWER", "NOTIFY", "VOLUME", "OTHER",
                                        ),
                                    ),
                                ),
                                "payload" to JsonObject(listOf("type" to "object")),
                            ),
                        ),
                        "required" to listOf("target_device", "command_type", "payload"),
                    ),
                ),
            ),
        )

        val result = chat(messages, tools = tools, jsonMode = true)

        // Si el modelo invocó una herramienta, respetar su decisión
        if (result.toolCalls.isNotEmpty()) {
            val call = result.toolCalls[0]
            val args = JSONObject(call.function.arguments)
            if (call.function.name == "send_remote_command") {
                args.put("decision", "remote")
                return args
            }
            if (call.function.name == "execute_local_action") {
                args.put("decision", "local")
                return args
            }
        }

        // Fallback: intentar parsear JSON de la respuesta
        return try {
            JSONObject(result.text)
        } catch (e: Exception) {
            JSONObject()
                .put("decision", "local")
                .put("target_device", JSONObject.NULL)
                .put("command_type", "OTHER")
                .put("payload", JSONObject().put("text", userText))
        }
    }
}
