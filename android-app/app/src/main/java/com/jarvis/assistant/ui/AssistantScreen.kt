package com.jarvis.assistant.ui

import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material.icons.outlined.Send
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
fun AssistantScreen(
    viewModel: AssistantViewModel,
    onMicTap: () -> Unit,
    onOpenSettings: () -> Unit,
) {
    val state by viewModel.state.collectAsState()
    val listState = rememberLazyListState()
    var typed by remember { mutableStateOf("") }

    LaunchedEffect(state.messages.size) {
        if (state.messages.isNotEmpty()) {
            listState.animateScrollToItem(state.messages.lastIndex)
        }
    }

    JarvisBackground {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(horizontal = 20.dp, vertical = 16.dp),
        ) {
            Header(onOpenSettings)

            if (!state.hasProvider || !state.supabaseConfigured) {
                SetupBanner(state.hasProvider, state.supabaseConfigured, onOpenSettings)
                Spacer(Modifier.height(12.dp))
            }

            LazyColumn(
                state = listState,
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                items(state.messages) { message -> MessageBubble(message) }
            }

            Spacer(Modifier.height(14.dp))

            Text(
                text = when (state.phase) {
                    AssistantPhase.LISTENING -> state.partialText.ifBlank { "Escuchando…" }
                    AssistantPhase.THINKING -> "Pensando…"
                    AssistantPhase.EXECUTING -> "Ejecutando…"
                    AssistantPhase.SPEAKING -> "Respondiendo…"
                    AssistantPhase.ERROR -> "Ocurrió un problema"
                    AssistantPhase.IDLE -> "Toca el orbe y habla, o escribe abajo"
                },
                color = Color(0xFF9FB3C8),
                fontSize = 13.sp,
                modifier = Modifier.fillMaxWidth(),
            )

            Spacer(Modifier.height(12.dp))

            Row(verticalAlignment = Alignment.CenterVertically) {
                OutlinedTextField(
                    value = typed,
                    onValueChange = { typed = it },
                    modifier = Modifier.weight(1f),
                    placeholder = { Text("Escribe una orden…") },
                    singleLine = true,
                    shape = RoundedCornerShape(24.dp),
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
                    keyboardActions = KeyboardActions(onSend = {
                        viewModel.onUserText(typed); typed = ""
                    }),
                    trailingIcon = {
                        IconButton(onClick = {
                            viewModel.onUserText(typed); typed = ""
                        }) {
                            Icon(Icons.Outlined.Send, contentDescription = "Enviar")
                        }
                    },
                )
                Spacer(Modifier.width(12.dp))
                MicOrb(state.phase, onMicTap)
            }
        }
    }
}

@Composable
private fun Header(onOpenSettings: () -> Unit) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(
                "J.A.R.V.I.S.",
                color = Color(0xFF38BDF8),
                fontSize = 24.sp,
                fontWeight = FontWeight.Bold,
                letterSpacing = 6.sp,
            )
            Text("Asistente de voz", color = Color(0xFF64748B), fontSize = 12.sp)
        }
        IconButton(onClick = onOpenSettings) {
            Icon(Icons.Filled.Settings, contentDescription = "Ajustes", tint = Color(0xFF9FB3C8))
        }
    }
}

@Composable
private fun SetupBanner(hasProvider: Boolean, supabaseReady: Boolean, onOpenSettings: () -> Unit) {
    val missing = buildList {
        if (!hasProvider) add("una API key gratuita")
        if (!supabaseReady) add("tu cuenta Supabase (para controlar la PC)")
    }.joinToString(" y ")

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .background(Color(0xFF1B2537), RoundedCornerShape(14.dp))
            .border(1.dp, Color(0xFF27364C), RoundedCornerShape(14.dp))
            .clickable { onOpenSettings() }
            .padding(14.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            "Falta configurar $missing. Toca aquí.",
            color = Color(0xFF7DD3FC),
            fontSize = 13.sp,
        )
    }
}

@Composable
private fun MessageBubble(message: ChatMessage) {
    val isUser = message.fromUser
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = if (isUser) Arrangement.End else Arrangement.Start,
    ) {
        Text(
            text = message.text,
            color = if (isUser) Color(0xFF03121F) else Color(0xFFE6F1FF),
            fontSize = 15.sp,
            modifier = Modifier
                .background(
                    if (isUser) Color(0xFF38BDF8) else Color(0xFF121A28),
                    RoundedCornerShape(
                        topStart = 18.dp, topEnd = 18.dp,
                        bottomStart = if (isUser) 18.dp else 4.dp,
                        bottomEnd = if (isUser) 4.dp else 18.dp,
                    ),
                )
                .padding(horizontal = 14.dp, vertical = 10.dp),
        )
    }
}

@Composable
private fun MicOrb(phase: AssistantPhase, onTap: () -> Unit) {
    val listening = phase == AssistantPhase.LISTENING
    val transition = rememberInfiniteTransition(label = "orb")
    val pulse by transition.animateFloat(
        initialValue = 1f,
        targetValue = if (listening) 1.12f else 1.04f,
        animationSpec = infiniteRepeatable(tween(900), RepeatMode.Reverse),
        label = "pulse",
    )

    Box(
        modifier = Modifier
            .size(62.dp)
            .scale(pulse)
            .background(
                Brush.radialGradient(
                    listOf(
                        if (listening) Color(0xFFF87171) else Color(0xFF38BDF8),
                        Color(0xFF0EA5E9),
                    )
                ),
                CircleShape,
            )
            .clickable(onClick = onTap),
        contentAlignment = Alignment.Center,
    ) {
        Icon(
            imageVector = if (listening) Icons.Filled.Stop else Icons.Filled.Mic,
            contentDescription = if (listening) "Detener" else "Hablar",
            tint = Color(0xFF03121F),
        )
    }
}
