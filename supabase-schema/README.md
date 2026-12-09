# Supabase schema — JARVIS

Configura la base de datos y los canales en tiempo real de JARVIS.

## Cómo aplicar

1. Entra en tu proyecto de [supabase.com](https://supabase.com).
2. Abre **SQL Editor**.
3. Pega todo el contenido de `schema.sql` y ejecútalo.
4. El script es **idempotente**: puedes volver a ejecutarlo sin efectos secundarios.

## Contenido

| Objeto | Descripción |
| --- | --- |
| `profiles` | Perfil extendido del usuario (`auth.users`). |
| `devices` | Dispositivos registrados del usuario (Android/Windows) con su token de dispositivo. |
| `device_commands` | Comandos emitidos entre dispositivos: `PENDING → RUNNING → COMPLETED/FAILED`. |
| **RLS** | Cada usuario solo ve/crea/edita/borra **sus propios** dispositivos y comandos. |
| **Realtime** | Publicación `jarvis_realtime` sobre `device_commands` para que el agente Windows reciba las órdenes al instante por WebSocket. |

## Políticas de seguridad (RLS)

- `profiles`: `SELECT/UPDATE` propio.
- `devices`: `SELECT/INSERT/UPDATE/DELETE` propio (el `user_id` se fija en `with_check`).
- `device_commands`: `SELECT/INSERT/UPDATE/DELETE` propio; el `status` solo lo actualiza el poseedor del comando.

> Importante: **no** des permisos de `authenticated` a la tabla sin RLS; el script activa RLS obligatoriamente.

## Notas

- `target_device` es `TEXT` con check `('ANDROID','WINDOWS')` para que ambos clientes puedan emitir y recibir sin ambigüedad.
- El agente Windows se suscribe a `jarvis_realtime` filtrando por su `user_id` y `target_device='WINDOWS'`.
- Para eventos `UPDATE`/`DELETE` por Realtime se activa `replica identity full` en `device_commands`.
