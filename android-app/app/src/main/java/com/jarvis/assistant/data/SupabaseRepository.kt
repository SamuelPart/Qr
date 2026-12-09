package com.jarvis.assistant.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.longOrNull
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.util.concurrent.TimeUnit

/** Sesión de Supabase Auth (JWT del usuario, necesario para RLS). */
data class Session(
    val accessToken: String,
    val refreshToken: String,
    val userId: String,
    val expiresAt: Long,
) {
    fun isExpired(): Boolean = System.currentTimeMillis() > expiresAt - 60_000
}

/**
 * Puente Android <-> Supabase.
 *
 * 1. Inicia sesión con email/contraseña (Supabase Auth) -> JWT de usuario.
 * 2. Inserta la orden en `device_commands` con ese JWT.
 * 3. Espera a que Windows escriba `response_text` y lo devuelve.
 *
 * Las políticas RLS de schema.sql exigen `auth.uid() = user_id`; por eso se
 * usa el JWT del usuario y NUNCA la anon key como si fuera sesión.
 */
class SupabaseRepository(private val prefs: AppPreferences) {

    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(25, TimeUnit.SECONDS)
        .build()

    @Volatile
    private var session: Session? = null

    fun isConfigured(): Boolean = prefs.isSupabaseConfigured()

    // --- Auth ---------------------------------------------------------------
    private fun signIn(): Session? {
        val url = prefs.supabaseUrl.ifBlank { return null }
        val body = Json.encodeToString(
            JsonObject.serializer(),
            JsonObject(mapOf(
                "email" to kotlinx.serialization.json.JsonPrimitive(prefs.supabaseEmail),
                "password" to kotlinx.serialization.json.JsonPrimitive(prefs.supabasePassword),
            )),
        )
        val request = Request.Builder()
            .url("$url/auth/v1/token?grant_type=password")
            .addHeader("apikey", prefs.supabaseAnonKey)
            .addHeader("Content-Type", "application/json")
            .post(body.toRequestBody(JSON_MEDIA))
            .build()

        return runCatching {
            client.newCall(request).execute().use { response ->
                val text = response.body?.string().orEmpty()
                if (!response.isSuccessful) return null
                val root = Json.parseToJsonElement(text).jsonObject
                val user = root["user"]?.jsonObject ?: return null
                Session(
                    accessToken = root["access_token"]?.jsonPrimitive?.content ?: return null,
                    refreshToken = root["refresh_token"]?.jsonPrimitive?.content ?: "",
                    userId = user["id"]?.jsonPrimitive?.content ?: return null,
                    expiresAt = System.currentTimeMillis() +
                        ((root["expires_in"]?.jsonPrimitive?.longOrNull ?: 3600L) * 1000L),
                ).also { session = it }
            }
        }.getOrNull()
    }

    private fun ensureSession(): Session? {
        val current = session
        if (current != null && !current.isExpired()) return current
        return signIn()
    }

    /** Valida credenciales (usado por Ajustes para dar feedback). */
    suspend fun testLogin(): Boolean = withContext(Dispatchers.IO) {
        session = null
        ensureSession() != null
    }

    // --- Comandos -----------------------------------------------------------
    /** Inserta una orden remota y devuelve el id de la fila creada. */
    private fun sendCommand(decision: CommandDecision): Pair<Session, String>? {
        val active = ensureSession() ?: return null
        val payloadJson = Json.encodeToString(
            JsonObject.serializer(), decision.payload,
        )
        val body = """
            {
              "user_id": "${active.userId}",
              "source_device": "ANDROID",
              "target_device": "${decision.targetDevice}",
              "command_type": "${decision.commandType}",
              "payload_json": $payloadJson,
              "status": "PENDING"
            }
        """.trimIndent()

        val request = Request.Builder()
            .url("${prefs.supabaseUrl}/rest/v1/device_commands")
            .addHeader("apikey", prefs.supabaseAnonKey)
            .addHeader("Authorization", "Bearer ${active.accessToken}")
            .addHeader("Content-Type", "application/json")
            .addHeader("Prefer", "return=representation")
            .post(body.toRequestBody(JSON_MEDIA))
            .build()

        return runCatching {
            client.newCall(request).execute().use { response ->
                if (!response.isSuccessful) return null
                val text = response.body?.string().orEmpty()
                val id = Json.parseToJsonElement(text).jsonArray.firstOrNull()
                    ?.jsonObject?.get("id")?.jsonPrimitive?.content ?: return null
                active to id
            }
        }.getOrNull()
    }

    /**
     * Envía la orden y espera a que Windows la complete.
     * Devuelve el texto de respuesta (o un mensaje de error legible).
     */
    suspend fun executeRemote(decision: CommandDecision, timeoutMs: Long = 25_000): String =
        withContext(Dispatchers.IO) {
            val (active, id) = sendCommand(decision)
                ?: return@withContext "No pude conectar con Supabase. Revisa tus datos y tu conexión en Ajustes."

            val deadline = System.currentTimeMillis() + timeoutMs
            while (System.currentTimeMillis() < deadline) {
                delay(1_500)
                val row = fetchCommand(id, active) ?: continue
                when (row["status"]?.jsonPrimitive?.content) {
                    "COMPLETED" -> return@withContext row["response_text"]
                        ?.jsonPrimitive?.content ?: "La orden se completó."
                    "FAILED" -> return@withContext row["error_text"]
                        ?.jsonPrimitive?.content ?: "La PC no pudo completar la orden."
                }
            }
            "Envié la orden, pero la PC aún no responde. Verifica que JARVIS esté abierto en Windows."
        }

    private fun fetchCommand(id: String, active: Session): JsonObject? = runCatching {
        val request = Request.Builder()
            .url("${prefs.supabaseUrl}/rest/v1/device_commands?id=eq.$id&select=*")
            .addHeader("apikey", prefs.supabaseAnonKey)
            .addHeader("Authorization", "Bearer ${active.accessToken}")
            .get()
            .build()
        client.newCall(request).execute().use { response ->
            if (!response.isSuccessful) return null
            val text = response.body?.string().orEmpty()
            Json.parseToJsonElement(text).jsonArray.firstOrNull()?.jsonObject
        }
    }.getOrNull()

    companion object {
        private val JSON_MEDIA = "application/json; charset=utf-8".toMediaType()
    }
}
