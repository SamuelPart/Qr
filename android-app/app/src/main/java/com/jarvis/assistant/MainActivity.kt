package com.jarvis.assistant

import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.core.content.ContextCompat
import androidx.lifecycle.lifecycleScope
import com.jarvis.assistant.data.SupabaseRepository
import com.jarvis.assistant.ui.AssistantScreen
import com.jarvis.assistant.ui.AssistantViewModel
import com.jarvis.assistant.ui.JarvisTheme
import com.jarvis.assistant.ui.SettingsScreen
import com.jarvis.assistant.voice.VoiceEngine
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class MainActivity : ComponentActivity() {

    private val viewModel: AssistantViewModel by viewModels()
    private var voice: VoiceEngine? = null

    private val micPermission = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) viewModel.startListening()
        else viewModel.onVoiceError("Necesito permiso de micrófono para escucharte.")
    }

    private val notificationPermission = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { /* opcional: solo para avisos */ }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val engine = VoiceEngine(
            context = this,
            onPartial = viewModel::onPartial,
            onResult = viewModel::onUserText,
            onError = viewModel::onVoiceError,
        )
        engine.initTts()
        voice = engine
        viewModel.attachVoice(engine)

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS)
            != PackageManager.PERMISSION_GRANTED
        ) {
            notificationPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
        }

        setContent {
            JarvisTheme {
                var showSettings by remember { mutableStateOf(false) }

                if (showSettings) {
                    SettingsScreen(
                        prefs = viewModel.prefs,
                        onTestLogin = { callback -> testLogin(callback) },
                        onClose = {
                            showSettings = false
                            viewModel.refreshConfigFlags()
                        },
                    )
                } else {
                    AssistantScreen(
                        viewModel = viewModel,
                        onMicTap = { if (isMicGranted()) viewModel.startListening()
                                     else micPermission.launch(Manifest.permission.RECORD_AUDIO) },
                        onOpenSettings = { showSettings = true },
                    )
                }
            }
        }
    }

    private fun testLogin(callback: (String) -> Unit) {
        lifecycleScope.launch {
            val ok = withContext(Dispatchers.IO) {
                SupabaseRepository(viewModel.prefs).testLogin()
            }
            callback(
                if (ok) "Conexión correcta ✓ Puedes controlar tu PC."
                else "No pude iniciar sesión. Revisa URL, anon key, correo y contraseña."
            )
        }
    }

    private fun isMicGranted(): Boolean =
        ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) ==
            PackageManager.PERMISSION_GRANTED

    override fun onDestroy() {
        super.onDestroy()
        voice?.release()
        voice = null
    }
}
