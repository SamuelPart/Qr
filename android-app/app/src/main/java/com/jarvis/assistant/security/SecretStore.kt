package com.jarvis.assistant.security

import android.content.Context
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey

/**
 * Almacén seguro para las API keys BYOK en Android.
 *
 * Usa [EncryptedSharedPreferences] (AES-256): las claves de los
 * proveedores LLM que el usuario ingresa **nunca** se guardan en texto
 * plano ni se envían a ningún servidor central.
 */
class SecretStore(context: Context) {

    private val prefs = EncryptedSharedPreferences.create(
        context.applicationContext,
        "jarvis_secure_prefs",
        MasterKey.Builder(context.applicationContext)
            .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
            .build(),
        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
    )

    fun setApiKey(providerId: String, apiKey: String) {
        prefs.edit().putString("api_key_$providerId", apiKey).apply()
    }

    fun getApiKey(providerId: String): String? =
        prefs.getString("api_key_$providerId", null)

    fun deleteApiKey(providerId: String) {
        prefs.edit().remove("api_key_$providerId").apply()
    }

    fun allKeys(): Map<String, String> {
        val out = mutableMapOf<String, String>()
        for (providerId in PROVIDER_IDS) {
            getApiKey(providerId)?.let { out[providerId] = it }
        }
        return out
    }

    companion object {
        private val PROVIDER_IDS =
            listOf("groq", "gemini", "openrouter", "cerebras", "mistral")
    }
}
