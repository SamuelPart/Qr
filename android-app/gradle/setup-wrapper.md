# Falta el Gradle wrapper (por diseño)

Este repo **no versiona** `gradle-wrapper.jar` porque es un binario.

Al abrir `android-app/` en Android Studio aparece el aviso:

> Gradle wrapper not found / Gradle project sync failed

Pulsa **"Generate Gradle Wrapper"** (o en la terminal: `gradle wrapper --gradle-version 8.9`).
La versión ya está fijada en `wrapper/gradle-wrapper.properties` → Gradle **8.9**.

Si tienes Gradle instalado y quieres el wrapper desde cero:

```bash
cd android-app
gradle wrapper --gradle-version 8.9
./gradlew assembleDebug
```

> CI: cuando se añadan los workflows (`.github/workflows/build-android.yml`),
> el paso `gradle wrapper --gradle-version 8.9` genera el wrapper antes de compilar.
