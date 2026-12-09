# Supabase — JARVIS

1. Crea el proyecto en [supabase.com](https://supabase.com) (plan gratuito).
2. **SQL Editor** → pega [`schema.sql`](schema.sql) → **Run**.
   El script es idempotente: puedes volver a ejecutarlo sin romper nada.
3. **Authentication → Users → Add user**: crea tu usuario con email y
   contraseña. Ese mismo par se usa para iniciar sesión en Android y en
   Windows (RLS exige un usuario autenticado de verdad, la anon key sola
   no basta).
4. **Project Settings → API**: copia `Project URL` y `anon public` key.
   - La `service_role` key **no** va en la app ni en el `.exe`.

## Qué pegar en cada dispositivo

| Dato | Android (Ajustes) | Windows |
|---|---|---|
| Project URL | ✔ | `config.json` o ventana de configuración |
| anon key | ✔ | ✔ |
| Correo + contraseña | ✔ (login Supabase Auth) | ✔ (se guarda en el keyring) |

No hay que copiar `user_id` a mano: se obtiene del inicio de sesión.

## Resultado

- Tablas `devices` y `device_commands` protegidas con RLS: cada usuario
  autenticado solo lee/escribe sus propios registros.
- Realtime (`postgres_changes`) habilitado en ambas tablas, así el agente
  Windows recibe las órdenes por WebSocket al instante.
- `completed_at` y `updated_at` se rellenan con triggers: el cliente no
  tiene que enviarlos.
- `devices` tiene índice único `(user_id, device_name)` para el heartbeat.
