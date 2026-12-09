package com.jarvis.assistant.ui

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.jarvis.assistant.data.AppPreferences
import com.jarvis.assistant.data.LlmProvider
import com.jarvis.assistant.data.ProviderCatalog

@Composable
fun SettingsScreen(
    prefs: AppPreferences,
    onTestLogin: (onResult: (String) -> Unit) -> Unit,
    onClose: () -> Unit,
) {
    var supabaseUrl by remember { mutableStateOf(prefs.supabaseUrl) }
    var anonKey by remember { mutableStateOf(prefs.supabaseAnonKey) }
    var email by remember { mutableStateOf(prefs.supabaseEmail) }
    var password by remember { mutableStateOf(prefs.supabasePassword) }
    var deviceName by remember { mutableStateOf(prefs.deviceName) }
    var providers by remember { mutableStateOf(prefs.loadProviders()) }
    var status by remember { mutableStateOf("") }

    fun persistSupabase() {
        prefs.supabaseUrl = supabaseUrl
        prefs.supabaseAnonKey = anonKey
        prefs.supabaseEmail = email
        prefs.supabasePassword = password
        prefs.deviceName = deviceName.ifBlank { "Mi Android" }
    }

    JarvisBackground {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp, vertical = 16.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = { persistSupabase(); onClose() }) {
                    Icon(
                        Icons.AutoMirrored.Filled.ArrowBack,
                        contentDescription = "Volver",
                        tint = Color(0xFF9FB3C8),
                    )
                }
                Text("Ajustes", color = Color(0xFFE6F1FF), fontSize = 22.sp,
                    fontWeight = FontWeight.Bold)
            }

            Spacer(Modifier.height(18.dp))
            SectionTitle("Conexión con tu PC (Supabase)")
            Hint("Crea el usuario en Supabase → Authentication → Users y usa el mismo " +
                "correo y contraseña aquí y en el agente Windows.")
            Spacer(Modifier.height(10.dp))

            Field("Project URL", supabaseUrl) { supabaseUrl = it }
            Spacer(Modifier.height(8.dp))
            Field("anon key (pública)", anonKey) { anonKey = it }
            Spacer(Modifier.height(8.dp))
            Field("Correo", email) { email = it }
            Spacer(Modifier.height(8.dp))
            Field("Contraseña", password, secret = true) { password = it }
            Spacer(Modifier.height(8.dp))
            Field("Nombre de este dispositivo", deviceName) { deviceName = it }

            Spacer(Modifier.height(12.dp))
            Button(onClick = {
                persistSupabase()
                status = "Conectando…"
                onTestLogin { result -> status = result }
            }) { Text("Probar conexión") }
            if (status.isNotBlank()) {
                Spacer(Modifier.height(8.dp))
                Text(status, color = Color(0xFF7DD3FC), fontSize = 13.sp)
            }

            Spacer(Modifier.height(24.dp))
            SectionTitle("API keys gratuitas (BYOK)")
            Hint("Se guardan cifradas en este teléfono y nunca se envían a Supabase. " +
                "Con una sola key activa JARVIS funciona; las demás son respaldo automático.")
            Spacer(Modifier.height(10.dp))

            providers.forEach { provider ->
                ProviderRow(provider) { updated ->
                    providers = providers.map { if (it.name == provider.name) updated else it }
                    prefs.setProviderKey(updated.name, updated.apiKey)
                    prefs.setProviderModel(updated.name, updated.model)
                    prefs.setProviderEnabled(updated.name, updated.enabled)
                }
                Spacer(Modifier.height(12.dp))
            }

            Spacer(Modifier.height(8.dp))
            Button(onClick = {
                persistSupabase()
                status = "Guardado ✓"
            }, modifier = Modifier.fillMaxWidth()) { Text("Guardar todo") }

            Spacer(Modifier.height(28.dp))
        }
    }
}

@Composable
private fun Field(label: String, value: String, secret: Boolean = false, onChange: (String) -> Unit) {
    OutlinedTextField(
        value = value,
        onValueChange = onChange,
        label = { Text(label) },
        singleLine = true,
        visualTransformation = if (secret) PasswordVisualTransformation() else
            androidx.compose.ui.text.input.VisualTransformation.None,
        modifier = Modifier.fillMaxWidth(),
    )
}

@Composable
private fun Hint(text: String) {
    Text(text, color = Color(0xFF64748B), fontSize = 12.sp)
}

@Composable
private fun ProviderRow(provider: LlmProvider, onChanged: (LlmProvider) -> Unit) {
    var key by remember(provider.name) { mutableStateOf(provider.apiKey) }
    var model by remember(provider.name) { mutableStateOf(provider.model) }
    var enabled by remember(provider.name) { mutableStateOf(provider.enabled) }

    Column(modifier = Modifier.fillMaxWidth()) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                ProviderCatalog.displayName(provider.name),
                color = Color(0xFFE6F1FF),
                fontSize = 15.sp,
                fontWeight = FontWeight.SemiBold,
                modifier = Modifier.weight(1f),
            )
            Switch(checked = enabled, onCheckedChange = {
                enabled = it
                onChanged(provider.copy(apiKey = key, model = model, enabled = it))
            })
        }

        if (enabled) {
            Spacer(Modifier.height(6.dp))
            Field("API key", key, secret = true) {
                key = it
                onChanged(provider.copy(apiKey = it, model = model, enabled = enabled))
            }
            Spacer(Modifier.height(6.dp))
            Field("Modelo", model) {
                model = it
                onChanged(provider.copy(apiKey = key, model = it, enabled = enabled))
            }
        }
        Spacer(Modifier.height(10.dp))
        HorizontalDivider(color = Color(0xFF1B2537))
    }
}

@Composable
private fun SectionTitle(text: String) {
    Text(
        text,
        color = Color(0xFF38BDF8),
        fontSize = 13.sp,
        fontWeight = FontWeight.Bold,
        letterSpacing = 1.sp,
    )
}
