-- ============================================================================
-- JARVIS — Esquema Supabase (Auth + Realtime / PostgreSQL)
-- ============================================================================
-- Cómo usarlo:
--   1. Crea un proyecto en https://supabase.com
--   2. SQL Editor → pega TODO este archivo → Run
--   3. Authentication → Users → "Add user" (email + contraseña).
--      Ese mismo correo/contraseña se usa en la app Android y en el agente
--      Windows para iniciar sesión (RLS exige un usuario autenticado).
--   4. Copia Project URL + anon key (Project Settings → API).
--
-- Privacidad: las API keys de los LLMs (BYOK) NO se guardan aquí.
-- Solo se guardan dispositivos y comandos, aislados por user_id con RLS.
-- Este script es idempotente: puedes ejecutarlo varias veces.
-- ============================================================================

create extension if not exists "pgcrypto";

-- ----------------------------------------------------------------------------
-- 1. Tabla: devices
-- ----------------------------------------------------------------------------
create table if not exists public.devices (
    id            uuid primary key default gen_random_uuid(),
    user_id       uuid not null references auth.users (id) on delete cascade,
    device_name   text not null default 'Mi dispositivo',
    device_type   text not null check (device_type in ('ANDROID', 'WINDOWS')),
    platform      text,
    is_online     boolean not null default false,
    last_seen_at  timestamptz,
    created_at    timestamptz not null default now(),
    updated_at    timestamptz not null default now(),
    -- Necesario para el upsert del heartbeat (on_conflict=user_id,device_name)
    constraint devices_user_device_unique unique (user_id, device_name)
);

create index if not exists idx_devices_user on public.devices (user_id);
create index if not exists idx_devices_user_type on public.devices (user_id, device_type);

-- ----------------------------------------------------------------------------
-- 2. Tabla: device_commands (puente Android <-> Windows)
-- ----------------------------------------------------------------------------
create table if not exists public.device_commands (
    id            uuid primary key default gen_random_uuid(),
    user_id       uuid not null references auth.users (id) on delete cascade,
    source_device text not null check (source_device in ('ANDROID', 'WINDOWS')),
    target_device text not null check (target_device in ('ANDROID', 'WINDOWS')),
    command_type  text not null default 'CHAT',
    payload_json  jsonb not null default '{}'::jsonb,
    status        text not null default 'PENDING'
                  check (status in ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')),
    response_text text,
    error_text    text,
    created_at    timestamptz not null default now(),
    updated_at    timestamptz not null default now(),
    completed_at  timestamptz
);

create index if not exists idx_commands_user_created
    on public.device_commands (user_id, created_at desc);
create index if not exists idx_commands_pending
    on public.device_commands (user_id, target_device, status)
    where status in ('PENDING', 'PROCESSING');

-- ----------------------------------------------------------------------------
-- 3. Triggers: updated_at + completed_at automáticos
-- ----------------------------------------------------------------------------
create or replace function public.touch_updated_at()
returns trigger
language plpgsql
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

-- Marca completed_at al pasar a COMPLETED/FAILED (el cliente no lo envía).
create or replace function public.touch_completed_at()
returns trigger
language plpgsql
as $$
begin
    if new.status in ('COMPLETED', 'FAILED') and new.completed_at is null then
        new.completed_at = now();
    elsif new.status in ('PENDING', 'PROCESSING') then
        new.completed_at = null;
    end if;
    return new;
end;
$$;

drop trigger if exists trg_devices_touch on public.devices;
create trigger trg_devices_touch
    before update on public.devices
    for each row execute function public.touch_updated_at();

drop trigger if exists trg_commands_touch on public.device_commands;
create trigger trg_commands_touch
    before update on public.device_commands
    for each row execute function public.touch_completed_at();

-- ----------------------------------------------------------------------------
-- 4. Row Level Security (RLS): cada usuario solo ve SUS datos
-- ----------------------------------------------------------------------------
alter table public.devices enable row level security;
alter table public.device_commands enable row level security;

-- devices
drop policy if exists "devices_select_own" on public.devices;
create policy "devices_select_own" on public.devices
    for select using (auth.uid() = user_id);

drop policy if exists "devices_insert_own" on public.devices;
create policy "devices_insert_own" on public.devices
    for insert with check (auth.uid() = user_id);

drop policy if exists "devices_update_own" on public.devices;
create policy "devices_update_own" on public.devices
    for update using (auth.uid() = user_id) with check (auth.uid() = user_id);

drop policy if exists "devices_delete_own" on public.devices;
create policy "devices_delete_own" on public.devices
    for delete using (auth.uid() = user_id);

-- device_commands
drop policy if exists "commands_select_own" on public.device_commands;
create policy "commands_select_own" on public.device_commands
    for select using (auth.uid() = user_id);

drop policy if exists "commands_insert_own" on public.device_commands;
create policy "commands_insert_own" on public.device_commands
    for insert with check (auth.uid() = user_id);

drop policy if exists "commands_update_own" on public.device_commands;
create policy "commands_update_own" on public.device_commands
    for update using (auth.uid() = user_id) with check (auth.uid() = user_id);

drop policy if exists "commands_delete_own" on public.device_commands;
create policy "commands_delete_own" on public.device_commands
    for delete using (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 5. Realtime: publicar ambas tablas para postgres_changes (WebSocket)
-- ----------------------------------------------------------------------------
do $$
begin
    if not exists (
        select 1 from pg_publication_tables
        where pubname = 'supabase_realtime' and schemaname = 'public'
          and tablename = 'device_commands'
    ) then
        alter publication supabase_realtime add table public.device_commands;
    end if;

    if not exists (
        select 1 from pg_publication_tables
        where pubname = 'supabase_realtime' and schemaname = 'public'
          and tablename = 'devices'
    ) then
        alter publication supabase_realtime add table public.devices;
    end if;
end
$$;

-- ----------------------------------------------------------------------------
-- 6. Limpieza opcional: comandos completados con más de 30 días.
-- ----------------------------------------------------------------------------
create or replace function public.cleanup_old_commands()
returns void
language plpgsql
as $$
begin
    delete from public.device_commands
    where status in ('COMPLETED', 'FAILED')
      and created_at < now() - interval '30 days';
end;
$$;

-- ============================================================================
-- Fin. Verifica en Table Editor que existan: devices, device_commands.
-- ============================================================================
