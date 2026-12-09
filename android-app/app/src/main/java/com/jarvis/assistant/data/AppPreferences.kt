package com.jarvis.assistant.data

import android.content.Context
import android.content.SharedPreferences
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey

/**
 * Preferencias locales cifradas (EncryptedSharedPreferences).
 *
 * IMPORTANTE: las API keys BYOK y la contraseña de Supabase viven SOLO aquí,
 * en el dispositivo. Nunca se envían a Supabase.
 */
class AppPreferences(context: Context) {

    private val prefs: SharedPreferences = runCatching {
        val masterKey = MasterKey.Builder(context)
            .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
            .build()
        EncryptedSharedPreferences.create(
            context,
            FILE_NAME,
            masterKey,
            EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
            EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
        ) as SharedPreferences
    }.getOrElse {
        context.getSharedPreferences("jarvis_fallback_prefs", Context.MODE_PRIVATE)
    }

    // --- Supabase ---
    var supabaseUrl: String
        get() = prefs.getString(KEY_URL, "") ?: ""
        set(value) = prefs.edit().putString(KEY_URL, value.trim().trimEnd('/')).apply()

    var supabaseAnonKey: String
        get() = prefs.getString(KEY_ANON, "") ?: ""
        set(value) = prefs.edit().putString(KEY_ANON, value.trim()).apply()

    var supabaseEmail: String
        get() = prefs.getString(KEY_EMAIL, "") ?: ""
        set(value) = prefs.edit().putString(KEY_EMAIL, value.trim()).apply()

    var supabasePassword: String
        get() = prefs.getString(KEY_PASSWORD, "") ?: ""
        set(value) = prefs.edit().putString(KEY_PASSWORD, value).apply()

    var deviceName: String
        get() = prefs.getString(KEY_DEVICE, "Mi Android") ?: "Mi Android"
        set(value) = prefs.edit().putString(KEY_DEVICE, value.trim()).apply()

    fun isSupabaseConfigured(): Boolean =
        supabaseUrl.isNotBlank() && supabaseAnonKey.isNotBlank() && supabaseEmail.isNotBlank()

    // --- LLM providers (BYOK) ---
    fun providerKey(name: String): String = prefs.getString("key_$name", "") ?: ""

    fun setProviderKey(name: String, value: String) =
        prefs.edit().putString("key_$name", value.trim()).apply()

    fun providerModel(name: String): String =
        prefs.getString("model_$name", null)
            ?: ProviderCatalog.defaults.firstOrNull { it.name == name }?.model
            ?: ""

    fun setProviderModel(name: String, value: String) =
        prefs.edit().putString("model_$name", value.trim()).apply()

    fun providerEnabled(name: String): Boolean = prefs.getBoolean("enabled_$name", true)

    fun setProviderEnabled(name: String, enabled: Boolean) =
        prefs.edit().putBoolean("enabled_$name", enabled).apply()

    fun loadProviders(): List<LlmProvider> = ProviderCatalog.defaults.map { p ->
        LlmProvider(
            name = p.name,
            apiKey = providerKey(p.name),
            model = providerModel(p.name),
            enabled = providerEnabled(p.name),
        )
    }

    fun hasAnyProvider(): Boolean = loadProviders().any { it.isUsable() }

    companion object {
        private const val FILE_NAME = "jarvis_secure_prefs"
        private const val KEY_URL = "supabase_url"
        private const val KEY_ANON = "supabase_anon_key"
        private const val KEY_EMAIL = "supabase_email"
        private const val KEY_PASSWORD = "supabase_password"
        private const val KEY_DEVICE = "device_name"
    }
}
