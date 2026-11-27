begin;

create table if not exists public.foodtour_chats (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  title text not null default 'Foodtour Hà Nội',
  trip_state jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

alter table public.foodtour_chats add column if not exists revision bigint not null default 0;
alter table public.foodtour_chats add column if not exists updated_at timestamptz not null default now();
alter table public.foodtour_chats enable row level security;
create index if not exists foodtour_chats_owner_latest_idx on public.foodtour_chats (user_id, updated_at desc);

create table if not exists public.foodtour_messages (
  id bigint generated always as identity primary key,
  chat_id uuid not null references public.foodtour_chats(id) on delete cascade,
  role text not null check (role in ('user', 'assistant')),
  content text not null check (char_length(content) > 0),
  created_at timestamptz not null default now()
);

alter table public.foodtour_messages enable row level security;
create index if not exists foodtour_messages_chat_idx on public.foodtour_messages (chat_id, id);

revoke all on public.foodtour_chats, public.foodtour_messages from public, anon, authenticated;
grant select, insert, update on public.foodtour_chats to authenticated;
grant select, insert on public.foodtour_messages to authenticated;

drop policy if exists "Owners access their chats" on public.foodtour_chats;
create policy "Owners access their chats" on public.foodtour_chats for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

drop policy if exists "Owners read messages" on public.foodtour_messages;
create policy "Owners read messages" on public.foodtour_messages for select to authenticated
  using (exists (select 1 from public.foodtour_chats c where c.id = chat_id and c.user_id = (select auth.uid())));

drop policy if exists "Owners add messages" on public.foodtour_messages;
create policy "Owners add messages" on public.foodtour_messages for insert to authenticated
  with check (exists (select 1 from public.foodtour_chats c where c.id = chat_id and c.user_id = (select auth.uid())));

create or replace function public.foodtour_save_turn(
  p_chat_id uuid, p_revision bigint, p_user text, p_assistant text, p_state jsonb
) returns bigint
language plpgsql security invoker set search_path = '' as $$
declare saved_revision bigint;
begin
  if p_user is null or char_length(p_user) not between 1 and 4000
    or p_assistant is null or char_length(p_assistant) not between 1 and 100000
    or jsonb_typeof(p_state) is distinct from 'object' or octet_length(p_state::text) > 524288 then
    raise exception using errcode = '22023', message = 'Invalid foodtour turn';
  end if;
  update public.foodtour_chats
    set revision = revision + 1, updated_at = now(), trip_state = p_state
    where id = p_chat_id and user_id = (select auth.uid()) and revision = p_revision
    returning revision into saved_revision;
  if not found then
    raise exception using errcode = 'PT409', message = 'Foodtour chat is stale or unavailable';
  end if;
  insert into public.foodtour_messages (chat_id, role, content)
    values (p_chat_id, 'user', p_user), (p_chat_id, 'assistant', p_assistant);
  return saved_revision;
end;
$$;

revoke all on function public.foodtour_save_turn(uuid,bigint,text,text,jsonb) from public, anon, authenticated;
grant execute on function public.foodtour_save_turn(uuid,bigint,text,text,jsonb) to authenticated;

commit;
