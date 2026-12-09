package com.jarvis.assistant.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color

private val JarvisColors = darkColorScheme(
    primary = Color(0xFF38BDF8),
    onPrimary = Color(0xFF03121F),
    secondary = Color(0xFF7DD3FC),
    background = Color(0xFF0A0F19),
    onBackground = Color(0xFFE6F1FF),
    surface = Color(0xFF121A28),
    onSurface = Color(0xFFE6F1FF),
    surfaceVariant = Color(0xFF1B2537),
    onSurfaceVariant = Color(0xFF9FB3C8),
    error = Color(0xFFF87171),
)

@Composable
fun JarvisTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = JarvisColors, content = content)
}

@Composable
fun JarvisBackground(content: @Composable () -> Unit) {
    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(JarvisColors.background)
    ) { content() }
}
