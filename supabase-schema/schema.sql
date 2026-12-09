-- ============================================================
-- JARVIS — Supabase schema (Auth + Realtime + PostgreSQL)
-- Aplicar en: Supabase SQL Editor. Idempotente.
-- ============================================================

-- 1) Habilitar RLS obligatorio en todas las tablas públicas
alter system set app.enable_rls = on;
select set_config('app.enable_rls', 'on', false);

-- ============================================================
-- 2) Perfil extendido del usuario
-- ============================================================
create table if not exists public.profiles (
    id          uuid primary key references auth.users(id) on delete cascade,
    display_name text,
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now()
);

alter table public.profiles enable row level security;

-- Política: cada usuario ve y actualiza su propio perfil
do $$
begin
    if not exists (
        select 1 from pg_policies
        where schemaname = 'public' and tablename = 'profiles' and policyname = 'profiles_select_own'
    ) then
        create policy profiles_select_own on public.profiles
            for select using (auth.uid() = id);
    end if;
    if not exists (
        select 1 from pg_policies
        where schemaname = 'public' and tablename = 'profiles' and policyname = 'profiles_update_own'
    ) then
        create policy profiles_update_own on public.profiles
            for update using (auth.uid() = id) with_check (auth.uid() = id);
    end if;
end $$;

-- ============================================================
-- 3) Dispositivos registrados
-- ============================================================
create table if not exists public.devices (
    id           uuid primary key default gen_random_uuid(),
    user_id      uuid not null references auth.users(id) on delete cascade,
    device_id    text not null unique,          -- token único generado por el cliente
    name         text,
    platform     text not null check (platform in ('ANDROID','WINDOWS')),
    is_active    boolean not null default true,
    last_seen_at timestamptz,
    created_at   timestamptz not null default now(),
    updated_at   timestamptz not null default now()
);

alter table public.devices enable row level security;

do $$
begin
    if not exists (
        select 1 from pg_policies
        where schemaname = 'public' and tablename = 'devices' and policyname = 'devices_select_own'
    ) then
        create policy devices_select_own on public.devices
            for select using (auth.uid() = user_id);
    end if;
    if not exists (
        select 1 from pg_policies
        where schemaname = 'public' and tablename = 'devices' and policyname = 'devices_insert_own'
    ) then
        create policy devices_insert_own on public.devices
            for insert with_check (auth.uid() = user_id);
    end if;
    if not exists (
        select 1 from pg_policies
        where schemaname = 'public' and tablename = 'devices' and policyname = 'devices_update_own'
    ) then
        create policy devices_update_own on public.devices
            for update using (auth.uid() = user_id) with_check (auth.uid() = user_id);
    end if;
    if not exists (
        select 1 from pg_policies
        where schemaname = 'public' and tablename = 'devices' and policyname = 'devices_delete_own'
    ) then
        create policy devices_delete_own on public.devices
            for delete using (auth.uid() = user_id);
    end if;
end $$;

-- ============================================================
-- 4) Comandos entre dispositivos
-- ============================================================
create table if not exists public.device_commands (
    id             uuid primary key default gen_random_uuid(),
    user_id        uuid not null references auth.users(id) on delete cascade,
    source_device  uuid references public.devices(id) on delete set null,
    target_device  text not null check (target_device in ('ANDROID','WINDOWS')),
    command_type   text not null,               -- OPEN_URL | OPEN_APP | WRITE_TEXT | ...
    payload_json   jsonb not null default '{}'::jsonb,
    status         text not null default 'PENDING'
                   check (status in ('PENDING','RUNNING','COMPLETED','FAILED')),
    response_text  text,
    error          text,
    created_at     timestamptz not null default now(),
    updated_at     timestamptz not null default now(),
    completed_at   timestamptz
);

alter table public.device_commands enable row level security;

-- Índices
create index if not exists device_commands_user_status_idx
    on public.device_commands (user_id, status);
create index if not exists device_commands_user_target_idx
    on public.device_commands (user_id, target_device, status);

-- Trigger para updated_at
create or replace function public.update_updated_at()
returns trigger
language plpgsql
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

do $$
begin
    if not exists (
        select 1 from pg_triggers
        where tgname = 'device_commands_set_updated_at'
    ) then
        create trigger device_commands_set_updated_at
            before update on public.device_commands
            for each row execute function public.update_updated_at();
    end if;
end $$;

-- Políticas RLS: solo el poseedor del comando
do $$
begin
    if not exists (
        select 1 from pg_policies
        where schemaname = 'public' and tablename = 'device_commands' and policyname = 'dc_select_own'
    ) then
        create policy dc_select_own on public.device_commands
            for select using (auth.uid() = user_id);
    end if;
    if not exists (
        select 1 from pg_policies
        where schemaname = 'public' and tablename = 'device_commands' and policyname = 'dc_insert_own'
    ) then
        create policy dc_insert_own on public.device_commands
            for insert with_check (auth.uid() = user_id);
    end if;
    if not exists (
        select 1 from pg_policies
        where schemaname = 'public' and tablename = 'device_commands' and policyname = 'dc_update_own'
    ) then
        create policy dc_update_own on public.device_commands
            for update using (auth.uid() = user_id) with_check (auth.uid() = user_id);
    end if;
    if not exists (
        select 1 from pg_policies
        where schemaname = 'public' and tablename = 'device_commands' and policyname = 'dc_delete_own'
    ) then
        create policy dc_delete_own on public.device_commands
            for delete using (auth.uid() = user_id);
    end if;
end $$;

-- ============================================================
-- 5) Realtime: publication para el canal de comandos
-- ============================================================
create publication if not exists jarvis_realtime with (select = true);

do $$
begin
    if exists (
        select 1 from pg_publication_tables
        where pubname = 'jarvis_realtime' and schemaname = 'public' and tablename = 'device_commands'
    ) then
        -- ya incluida; asegurar select + update replication
        alter publication jarvis_realtime enable select;
    else
        alter publication jarvis_realtime add table public.device_commands;
        alter publication jarvis_realtime enable select;
    end if;
end $$;

-- Para que Realtime replique UPDATE/DELETE, replica identity full
alter table public.device_commands replica identity full;

-- ============================================================
-- 6) (Opcional) Helper: marcar comando como completado
-- ============================================================
create or replace function public.complete_device_command(
    cmd_id uuid,
    ok boolean,
    response text
)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
    update public.device_commands
    set status = case when ok then 'COMPLETED' else 'FAILED' end,
        response_text = response,
        completed_at = now()
    where id = cmd_id;
end;
$$;

-- ============================================================
-- Fin del schema
-- ============================================================
