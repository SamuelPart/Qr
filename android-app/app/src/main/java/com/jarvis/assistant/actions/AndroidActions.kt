package com.jarvis.assistant.actions

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.AlarmClock
import android.provider.Settings
import com.jarvis.assistant.data.CommandDecision
import kotlinx.serialization.json.jsonPrimitive

/**
 * Acciones locales de Android.
 *
 * Se usan intents públicos (DIAL, SENDTO, geo:) en lugar de CALL_PHONE /
 * SEND_SMS para cumplir las políticas de Google Play y pedir mínimos permisos.
 */
class AndroidActions(private val context: Context) {

    /** Ejecuta la orden; devuelve el texto que debe decir JARVIS. */
    fun execute(decision: CommandDecision): String {
        val payload = decision.payload
        return try {
            when (decision.commandType.uppercase()) {
                "OPEN_APP" -> openApp(payload["app"]?.jsonPrimitive?.content.orEmpty())
                "OPEN_URL" -> openUrl(payload["url"]?.jsonPrimitive?.content.orEmpty())
                "CALL" -> dial(payload["number"]?.jsonPrimitive?.content.orEmpty())
                "SEND_SMS" -> sendSms(
                    payload["number"]?.jsonPrimitive?.content.orEmpty(),
                    payload["message"]?.jsonPrimitive?.content.orEmpty(),
                )
                "MAPS" -> openMaps(payload["query"]?.jsonPrimitive?.content.orEmpty())
                "SET_ALARM" -> setAlarm(
                    payload["hour"]?.jsonPrimitive?.content?.toIntOrNull() ?: 7,
                    payload["minute"]?.jsonPrimitive?.content?.toIntOrNull() ?: 0,
                    payload["label"]?.jsonPrimitive?.content.orEmpty(),
                )
                "OPEN_SETTINGS" -> {
                    context.startActivity(
                        Intent(Settings.ACTION_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    )
                    "Abriendo ajustes."
                }
                else -> decision.spokenResponse
            }
        } catch (e: Exception) {
            "No pude completar la acción: ${e.message}"
        }
    }

    private fun openUrl(url: String): String {
        val full = if (url.startsWith("http")) url else "https://$url"
        launch(Intent(Intent.ACTION_VIEW, Uri.parse(full)))
        return "Abriendo el navegador."
    }

    private fun openApp(name: String): String {
        val pkg = context.packageManager.getInstalledApplications(0).firstOrNull { app ->
            val label = context.packageManager.getApplicationLabel(app).toString()
            label.equals(name, ignoreCase = true)
        } ?: return "No encontré la app $name."

        val intent = context.packageManager.getLaunchIntentForPackage(pkg.packageName)
            ?: return "La app $name no se puede abrir directamente."
        launch(intent)
        return "Abriendo $name."
    }

    private fun dial(number: String): String {
        launch(Intent(Intent.ACTION_DIAL, Uri.parse("tel:${Uri.encode(number)}")))
        return "Te dejo el número marcado, solo confirma la llamada."
    }

    private fun sendSms(number: String, message: String): String {
        launch(
            Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:$number")).apply {
                putExtra("sms_body", message)
            }
        )
        return "Preparé el mensaje, solo pulsa enviar."
    }

    private fun openMaps(query: String): String {
        launch(Intent(Intent.ACTION_VIEW, Uri.parse("geo:0,0?q=${Uri.encode(query)}")))
        return "Abriendo el mapa."
    }

    private fun setAlarm(hour: Int, minute: Int, label: String): String {
        launch(
            Intent(AlarmClock.ACTION_SET_ALARM).apply {
                putExtra(AlarmClock.EXTRA_HOUR, hour)
                putExtra(AlarmClock.EXTRA_MINUTES, minute)
                putExtra(AlarmClock.EXTRA_MESSAGE, label)
                putExtra(AlarmClock.EXTRA_SKIP_UI, true)
            }
        )
        return "Alarma puesta a las ${"%02d:%02d".format(hour, minute)}."
    }

    private fun launch(intent: Intent) {
        context.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }
}
