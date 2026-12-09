package com.jarvis.assistant.llm

/**
 * Error de un proveedor LLM, con código HTTP y si es retryable.
 * El router rota automáticamente cuando `retryable` es true.
 */
class LLMException(
    val provider: String,
    val statusCode: Int,
    override val message: String,
) : Exception("[$provider] HTTP $statusCode: $message") {

    /** 429 (rate limit), 503, 5xx y timeout son retryables: rotar. */
    val retryable: Boolean
        get() = statusCode == 429 || statusCode == 503 || statusCode >= 500
}
