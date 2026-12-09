# JARVIS ProGuard — mantener serializacion y modelos de red
-keepattributes Signature, InnerClasses, EnclosingMethod
-keepattributes *Annotation*
-keep class com.jarvis.assistant.data.** { *; }
-dontwarn kotlinx.serialization.**
