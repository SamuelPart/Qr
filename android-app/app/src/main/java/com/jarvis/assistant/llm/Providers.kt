package com.jarvis.assistant.llm

/**
 * Catálogo de proveedores LLM gratuitos (BYOK).
 * Cada proveedor define: baseUrl, modelo por defecto y lista de modelos.
 *
 * Todos usan el formato OpenAI-compatible `/chat/completions`.
 */

data class ProviderConfig(
    val id: String,
    val label: String,
    val baseUrl: String,
    val defaultModel: String,
    val models: List<String>,
)

object ProviderCatalog {

    val GROQ = ProviderConfig(
        id = "groq",
        label = "Groq",
        baseUrl = "https://api.groq.com/openai/v1/chat/completions",
        defaultModel = "llama-3.3-70b-versatile",
        models = listOf(
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "llama-3.1-70b-versatile",
            "mixtral-8x7b-32768",
        ),
    )

    val GEMINI = ProviderConfig(
        id = "gemini",
        label = "Google AI Studio (Gemini)",
        baseUrl = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        defaultModel = "gemini-2.0-flash",
        models = listOf("gemini-2.0-flash", "gemini-1.5-flash", "gemini-1.5-pro"),
    )

    val OPENROUTER = ProviderConfig(
        id = "openrouter",
        label = "OpenRouter",
        baseUrl = "https://openrouter.ai/api/v1/chat/completions",
        defaultModel = "meta-llama/llama-3.3-70b-instruct:free",
        models = listOf(
            "meta-llama/llama-3.3-70b-instruct:free",
            "google/gemini-2.0-flash-exp:free",
            "deepseek/deepseek-chat:free",
            "qwen/qwen-2.5-72b-instruct:free",
        ),
    )

    val CEREBRAS = ProviderConfig(
        id = "cerebras",
        label = "Cerebras",
        baseUrl = "https://api.cerebras.ai/v1/chat/completions",
        defaultModel = "llama3.1-8b",
        models = listOf("llama3.1-8b", "llama-3.3-70b"),
    )

    val MISTRAL = ProviderConfig(
        id = "mistral",
        label = "Mistral",
        baseUrl = "https://api.mistral.ai/v1/chat/completions",
        defaultModel = "mistral-large-latest",
        models = listOf("mistral-large-latest", "mistral-small-latest", "open-mistral-nemo"),
    )

    val ALL: List<ProviderConfig> = listOf(GROQ, GEMINI, OPENROUTER, CEREBRAS, MISTRAL)

    /** Orden de prioridad por defecto (rotación). */
    val DEFAULT_ORDER: List<String> = listOf("groq", "gemini", "openrouter", "cerebras", "mistral")

    fun byId(id: String): ProviderConfig? = ALL.firstOrNull { it.id == id }
}
