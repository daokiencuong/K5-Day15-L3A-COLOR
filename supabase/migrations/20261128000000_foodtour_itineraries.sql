begin;

create table public.itineraries (
    id uuid primary key,
    owner_id uuid not null references auth.users(id) on delete cascade,
    request_text text not null check (char_length(request_text) between 1 and 4000),
    plan jsonb not null check (
        jsonb_typeof(plan) = 'object' and plan @> '{"status":"lich_hop_le"}'::jsonb
    ),
    pending jsonb check (
        pending is null or (
            jsonb_typeof(pending) = 'object'
            and jsonb_typeof(pending -> 'request_text') is not distinct from 'string'
            and char_length(pending ->> 'request_text') between 1 and 4000
            and pending @> '{"plan":{"status":"lich_hop_le"}}'::jsonb
        )
    ),
    version integer not null default 1 check (version > 0),
    updated_at timestamptz not null default now()
);

create index itineraries_owner_updated on public.itineraries (owner_id, updated_at desc, id);

alter table public.itineraries enable row level security;

revoke all on table public.itineraries from public, anon, authenticated, service_role;
grant select on table public.itineraries to authenticated;
grant select, insert, update on table public.itineraries to service_role;

create policy "Read own foodtour itineraries"
on public.itineraries for select to authenticated
using ((select auth.uid()) = owner_id);

commit;
