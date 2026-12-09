package com.jarvis.assistant.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.jarvis.assistant.actions.AndroidActions
import com.jarvis.assistant.data.AppPreferences
import com.jarvis.assistant.data.CommandDecision
import com.jarvis.assistant.data.LlmRouter
import com.jarvis.assistant.data.SupabaseRepository
import com.jarvis.assistant.voice.VoiceEngine
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class AssistantPhase { IDLE, LISTENING, THINKING, EXECUTING, SPEAKING, ERROR }

data class ChatMessage(
    val fromUser: Boolean,
    val text: String,
    val timestamp: Long = System.currentTimeMillis(),
)

data class AssistantUiState(
    val phase: AssistantPhase = AssistantPhase.IDLE,
    val partialText: String = "",
    val messages: List<ChatMessage> = emptyList(),
    val supabaseConfigured: Boolean = false,
    val hasProvider: Boolean = false,
)

class AssistantViewModel(app: Application) : AndroidViewModel(app) {

    val prefs = AppPreferences(app)
    private val router = LlmRouter(prefs)
    private val supabase = SupabaseRepository(prefs)
    private val androidActions = AndroidActions(app)

    private val _state = MutableStateFlow(AssistantUiState())
    val state: StateFlow<AssistantUiState> = _state.asStateFlow()

    private var voice: VoiceEngine? = null

    fun attachVoice(engine: VoiceEngine) {
        voice = engine
        refreshConfigFlags()
    }

    fun refreshConfigFlags() {
        _state.update {
            it.copy(
                supabaseConfigured = supabase.isConfigured(),
                hasProvider = prefs.hasAnyProvider(),
            )
        }
    }

    fun startListening() {
        if (!prefs.hasAnyProvider()) {
            respondLocally(
                "Primero agrega una API key gratuita en Ajustes. " +
                    "Por ejemplo en console.groq.com/keys."
            )
            return
        }
        _state.update { it.copy(phase = AssistantPhase.LISTENING, partialText = "") }
        voice?.startListening()
    }

    fun stopListening() {
        voice?.stopListening()
        _state.update { it.copy(phase = AssistantPhase.IDLE) }
    }

    fun onPartial(text: String) = _state.update { it.copy(partialText = text) }

    fun onVoiceError(message: String) {
        _state.update { it.copy(phase = AssistantPhase.ERROR) }
        appendAssistant(message)
        voice?.speak(message)
        _state.update { it.copy(phase = AssistantPhase.IDLE) }
    }

    /** Texto reconocido (voz o teclado) -> LLM -> acción local o remota. */
    fun onUserText(text: String) {
        val clean = text.trim()
        if (clean.isEmpty()) return

        _state.update {
            it.copy(
                phase = AssistantPhase.THINKING,
                partialText = "",
                messages = it.messages + ChatMessage(fromUser = true, text = clean),
            )
        }

        viewModelScope.launch {
            val decision = router.route(clean)
            handleDecision(decision)
        }
    }

    private suspend fun handleDecision(decision: CommandDecision) {
        _state.update { it.copy(phase = AssistantPhase.EXECUTING) }

        val response = when {
            decision.isChat -> decision.spokenResponse
            decision.isRemote -> if (supabase.isConfigured()) {
                supabase.executeRemote(decision)
            } else {
                "Para controlar tu PC necesito la configuración de Supabase en Ajustes."
            }
            else -> androidActions.execute(decision).ifBlank { decision.spokenResponse }
        }

        _state.update { it.copy(phase = AssistantPhase.SPEAKING) }
        appendAssistant(response)
        voice?.speak(response)
        _state.update { it.copy(phase = AssistantPhase.IDLE) }
    }

    private fun respondLocally(message: String) {
        appendAssistant(message)
        voice?.speak(message)
    }

    private fun appendAssistant(text: String) = _state.update {
        it.copy(messages = it.messages + ChatMessage(fromUser = false, text = text))
    }

    fun clearChat() = _state.update { it.copy(messages = emptyList()) }

    override fun onCleared() {
        super.onCleared()
        voice?.release()
    }
}
