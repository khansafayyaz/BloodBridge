-- Blood Bridge schema for Supabase (PostgreSQL)
create extension if not exists pgcrypto;

-- Types are guarded so the script can be re-run safely (DEF-05).
do $$ begin
  if not exists (select 1 from pg_type where typname = 'member_role' and typnamespace = 'public'::regnamespace) then
    create type public.member_role as enum ('donor','requester','admin');
  end if;
  if not exists (select 1 from pg_type where typname = 'request_status' and typnamespace = 'public'::regnamespace) then
    create type public.request_status as enum ('pending','contacted','fulfilled','cancelled');
  end if;
  if not exists (select 1 from pg_type where typname = 'response_status' and typnamespace = 'public'::regnamespace) then
    create type public.response_status as enum ('interested','withdrawn');
  end if;
end $$;

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text not null check (char_length(full_name) between 2 and 80),
  phone text not null default '',
  city text not null default '',
  area text not null default '',
  role public.member_role not null default 'requester',
  blood_group text check (blood_group in ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
  age int check (age is null or age between 18 and 100),
  availability boolean not null default false,
  verified boolean not null default false,
  relationship text not null default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint donor_blood_group_required check (role <> 'donor' or blood_group is not null)
);

create table if not exists public.blood_requests (
  id uuid primary key default gen_random_uuid(),
  requester_id uuid not null references public.profiles(id) on delete cascade,
  target_donor_id uuid references public.profiles(id) on delete set null,
  blood_group text not null check (blood_group in ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
  units int not null check (units between 1 and 10),
  city text not null,
  area text not null default '',
  hospital text not null,
  needed_by date not null,
  urgency text not null check (urgency in ('Normal','Urgent','Critical')),
  contact text not null,
  note text not null default '',
  public_visible boolean not null default false,
  status public.request_status not null default 'pending',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.request_responses (
  id uuid primary key default gen_random_uuid(),
  request_id uuid not null references public.blood_requests(id) on delete cascade,
  donor_id uuid not null references public.profiles(id) on delete cascade,
  status public.response_status not null default 'interested',
  created_at timestamptz not null default now(),
  unique(request_id, donor_id)
);

create table if not exists public.donation_history (
  id uuid primary key default gen_random_uuid(),
  donor_id uuid not null references public.profiles(id) on delete cascade,
  donation_date date not null,
  facility text not null,
  note text not null default '',
  created_at timestamptz not null default now()
);

create table if not exists public.notifications (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles(id) on delete cascade,
  title text not null,
  message text not null,
  is_read boolean not null default false,
  created_at timestamptz not null default now()
);

create index if not exists profiles_donor_search_idx on public.profiles(role,blood_group,city,availability,verified);
create index if not exists blood_requests_search_idx on public.blood_requests(status,blood_group,city,needed_by);
create index if not exists blood_requests_requester_idx on public.blood_requests(requester_id,created_at desc);
create index if not exists notifications_user_idx on public.notifications(user_id,created_at desc);

create or replace function public.is_admin()
returns boolean language sql stable security definer set search_path = public
as $$ select exists(select 1 from public.profiles where id = auth.uid() and role = 'admin'); $$;

-- New accounts can only choose donor/requester. Admin is assigned manually by an existing project owner.
create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path = public
as $$
declare chosen_role public.member_role;
begin
  chosen_role := case when new.raw_user_meta_data->>'role' = 'donor' then 'donor'::public.member_role else 'requester'::public.member_role end;
  insert into public.profiles(id, full_name, phone, city, area, role, blood_group, age, relationship)
  values (
    new.id,
    coalesce(nullif(new.raw_user_meta_data->>'full_name',''), split_part(new.email,'@',1)),
    coalesce(new.raw_user_meta_data->>'phone',''),
    coalesce(new.raw_user_meta_data->>'city',''),
    coalesce(new.raw_user_meta_data->>'area',''),
    chosen_role,
    nullif(new.raw_user_meta_data->>'blood_group',''),
    nullif(new.raw_user_meta_data->>'age','')::int,
    coalesce(new.raw_user_meta_data->>'relationship','')
  );
  return new;
end; $$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users for each row execute procedure public.handle_new_user();

create or replace function public.touch_updated_at()
returns trigger language plpgsql as $$ begin new.updated_at = now(); return new; end; $$;
drop trigger if exists profiles_touch_updated_at on public.profiles;
create trigger profiles_touch_updated_at before update on public.profiles for each row execute procedure public.touch_updated_at();
drop trigger if exists requests_touch_updated_at on public.blood_requests;
create trigger requests_touch_updated_at before update on public.blood_requests for each row execute procedure public.touch_updated_at();

alter table public.profiles enable row level security;
alter table public.blood_requests enable row level security;
alter table public.request_responses enable row level security;
alter table public.donation_history enable row level security;
alter table public.notifications enable row level security;

-- Profiles: members can read their own profile; authenticated members can discover only verified donor profiles.
drop policy if exists "profile read own or verified donor or admin" on public.profiles;
create policy "profile read own or verified donor or admin" on public.profiles for select to authenticated
using (id = auth.uid() or (role = 'donor' and verified = true) or public.is_admin());
drop policy if exists "profile insert self only" on public.profiles;
create policy "profile insert self only" on public.profiles for insert to authenticated with check (id = auth.uid() and role in ('donor','requester'));
drop policy if exists "profile update self safe fields" on public.profiles;
create policy "profile update self safe fields" on public.profiles for update to authenticated
using (id = auth.uid() or public.is_admin())
with check ((id = auth.uid() and role in ('donor','requester') and verified = (select p.verified from public.profiles p where p.id = auth.uid())) or public.is_admin());
drop policy if exists "profile admin delete" on public.profiles;
create policy "profile admin delete" on public.profiles for delete to authenticated using (public.is_admin());

-- Requests: public preview only exposes explicitly public, non-cancelled requests. Signed-in donors see open requests.
drop policy if exists "requests visible to relevant members" on public.blood_requests;
create policy "requests visible to relevant members" on public.blood_requests for select to authenticated
using (requester_id = auth.uid() or public.is_admin() or (status in ('pending','contacted') and exists(select 1 from public.profiles p where p.id=auth.uid() and p.role='donor')) or (public_visible = true and status <> 'cancelled'));
drop policy if exists "requesters create own requests" on public.blood_requests;
create policy "requesters create own requests" on public.blood_requests for insert to authenticated
with check (requester_id = auth.uid() and exists(select 1 from public.profiles p where p.id=auth.uid() and p.role='requester'));
drop policy if exists "requester update own and admin update" on public.blood_requests;
create policy "requester update own and admin update" on public.blood_requests for update to authenticated
using (requester_id = auth.uid() or public.is_admin()) with check (requester_id = auth.uid() or public.is_admin());
drop policy if exists "admin delete requests" on public.blood_requests;
create policy "admin delete requests" on public.blood_requests for delete to authenticated using (public.is_admin());

-- Responses: donor can respond to open requests; requester can read responses to their own request.
drop policy if exists "response read participant or admin" on public.request_responses;
create policy "response read participant or admin" on public.request_responses for select to authenticated
using (donor_id = auth.uid() or public.is_admin() or exists(select 1 from public.blood_requests r where r.id=request_id and r.requester_id=auth.uid()));
drop policy if exists "donor create own response" on public.request_responses;
create policy "donor create own response" on public.request_responses for insert to authenticated
with check (donor_id = auth.uid() and exists(select 1 from public.profiles p where p.id=auth.uid() and p.role='donor') and exists(select 1 from public.blood_requests r where r.id=request_id and r.status in ('pending','contacted') and (r.target_donor_id is null or r.target_donor_id=auth.uid())));
drop policy if exists "donor withdraw own response or admin" on public.request_responses;
create policy "donor withdraw own response or admin" on public.request_responses for update to authenticated
using (donor_id=auth.uid() or public.is_admin()) with check (donor_id=auth.uid() or public.is_admin());
drop policy if exists "admin delete responses" on public.request_responses;
create policy "admin delete responses" on public.request_responses for delete to authenticated using (public.is_admin());

-- Donation records are private to the donor and admins.
drop policy if exists "donations read own or admin" on public.donation_history;
create policy "donations read own or admin" on public.donation_history for select to authenticated using (donor_id=auth.uid() or public.is_admin());
drop policy if exists "donor add own donation record" on public.donation_history;
create policy "donor add own donation record" on public.donation_history for insert to authenticated
with check (donor_id=auth.uid() and exists(select 1 from public.profiles p where p.id=auth.uid() and p.role='donor'));
drop policy if exists "donor update own donation or admin" on public.donation_history;
create policy "donor update own donation or admin" on public.donation_history for update to authenticated using (donor_id=auth.uid() or public.is_admin()) with check (donor_id=auth.uid() or public.is_admin());
drop policy if exists "donor delete own donation or admin" on public.donation_history;
create policy "donor delete own donation or admin" on public.donation_history for delete to authenticated using (donor_id=auth.uid() or public.is_admin());

-- Notifications are private.
drop policy if exists "notification read own or admin" on public.notifications;
create policy "notification read own or admin" on public.notifications for select to authenticated using (user_id=auth.uid() or public.is_admin());
drop policy if exists "notification update own or admin" on public.notifications;
create policy "notification update own or admin" on public.notifications for update to authenticated using (user_id=auth.uid() or public.is_admin()) with check (user_id=auth.uid() or public.is_admin());
drop policy if exists "admin create notifications" on public.notifications;
create policy "admin create notifications" on public.notifications for insert to authenticated with check (public.is_admin() or user_id=auth.uid());
drop policy if exists "admin delete notifications" on public.notifications;
create policy "admin delete notifications" on public.notifications for delete to authenticated using (public.is_admin());

grant usage on schema public to anon, authenticated;
grant select on public.blood_requests to anon;
-- Public role sees only public-visible requests due to this additional anon policy.
drop policy if exists "anon public request preview" on public.blood_requests;
create policy "anon public request preview" on public.blood_requests for select to anon using (public_visible = true and status <> 'cancelled');
grant select, insert, update, delete on public.profiles, public.blood_requests, public.request_responses, public.donation_history, public.notifications to authenticated;
grant select on public.profiles to authenticated;

-- Server-side notifications: clients cannot create notifications for arbitrary users.
create or replace function public.notify_matching_donors()
returns trigger language plpgsql security definer set search_path = public
as $$
begin
  insert into public.notifications(user_id,title,message)
  select p.id,'Potential blood request',new.blood_group || ' request in ' || new.city || '. Open Blood Requests to review.'
  from public.profiles p
  where p.role='donor' and p.verified=true and p.blood_group=new.blood_group
    and p.availability=true and p.id <> new.requester_id
    and ((new.target_donor_id is null and lower(p.city)=lower(new.city)) or p.id=new.target_donor_id);
  return new;
end; $$;
drop trigger if exists blood_request_notify_donors on public.blood_requests;
create trigger blood_request_notify_donors after insert on public.blood_requests for each row execute procedure public.notify_matching_donors();

create or replace function public.notify_requester_of_response()
returns trigger language plpgsql security definer set search_path = public
as $$
declare requester uuid;
begin
  select requester_id into requester from public.blood_requests where id=new.request_id;
  if requester is not null then
    update public.blood_requests set status='contacted' where id=new.request_id and status='pending';
    insert into public.notifications(user_id,title,message)
    values(requester,'A donor responded','A potential donor has responded to your blood request. Confirm arrangements with your healthcare facility.');
  end if;
  return new;
end; $$;
drop trigger if exists response_notify_requester on public.request_responses;
create trigger response_notify_requester after insert on public.request_responses for each row execute procedure public.notify_requester_of_response();

create or replace function public.notify_requester_of_status()
returns trigger language plpgsql security definer set search_path = public
as $$
begin
  if new.status is distinct from old.status then
    insert into public.notifications(user_id,title,message)
    values(new.requester_id,'Request status updated','Your ' || new.blood_group || ' request status changed to ' || new.status || '. Please confirm outcomes with your healthcare facility.');
  end if;
  return new;
end; $$;
drop trigger if exists request_status_notify_requester on public.blood_requests;
create trigger request_status_notify_requester after update of status on public.blood_requests for each row execute procedure public.notify_requester_of_status();

-- Aggregated public statistics; exposes counts only, never member records.
create or replace function public.public_stats()
returns table(donor_count bigint, request_count bigint, fulfilled_count bigint)
language sql stable security definer set search_path = public
as $$
  select
    (select count(*) from public.profiles where role='donor' and verified=true),
    (select count(*) from public.blood_requests),
    (select count(*) from public.blood_requests where status='fulfilled');
$$;
grant execute on function public.public_stats() to anon, authenticated;

-- Replace broad donor-profile reads with a minimal directory RPC so phone/email are not exposed in search results.
drop policy if exists "profile read own or verified donor or admin" on public.profiles;
drop policy if exists "profile read own or admin" on public.profiles;
create policy "profile read own or admin" on public.profiles for select to authenticated
using (id = auth.uid() or public.is_admin());

create or replace function public.get_donor_directory()
returns table(id uuid, full_name text, blood_group text, city text, area text, availability boolean, verified boolean)
language plpgsql stable security definer set search_path = public
as $$
begin
  if auth.uid() is null then raise exception 'Authentication required'; end if;
  if not exists(select 1 from public.profiles p where p.id=auth.uid() and (p.role='requester' or p.role='admin')) then
    return;
  end if;
  return query select p.id,p.full_name,p.blood_group,p.city,p.area,p.availability,p.verified
    from public.profiles p where p.role='donor' and p.verified=true;
end; $$;
grant execute on function public.get_donor_directory() to authenticated;

create table if not exists public.contact_messages (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(name) between 2 and 80),
  email text not null check (char_length(email) between 5 and 254),
  subject text not null check (char_length(subject) between 3 and 120),
  message text not null check (char_length(message) between 10 and 2000),
  created_at timestamptz not null default now()
);
alter table public.contact_messages enable row level security;
drop policy if exists "public can send contact message" on public.contact_messages;
create policy "public can send contact message" on public.contact_messages for insert to anon,authenticated
with check (char_length(name) between 2 and 80 and char_length(email) between 5 and 254 and char_length(message) between 10 and 2000);
drop policy if exists "admin reads contact messages" on public.contact_messages;
create policy "admin reads contact messages" on public.contact_messages for select to authenticated using (public.is_admin());
grant insert on public.contact_messages to anon,authenticated;
grant select on public.contact_messages to authenticated;

-- Tighten donor request visibility to matching blood group/city or a direct targeted request.
drop policy if exists "requests visible to relevant members" on public.blood_requests;
create policy "requests visible to relevant members" on public.blood_requests for select to authenticated
using (
  requester_id = auth.uid() or public.is_admin() or
  (status in ('pending','contacted') and exists(
    select 1 from public.profiles p where p.id=auth.uid() and p.role='donor'
      and p.blood_group=blood_requests.blood_group
      and (lower(p.city)=lower(blood_requests.city) or blood_requests.target_donor_id=auth.uid())
  ))
);

-- Anonymous visitors receive a minimal public preview, never contact details or private notes.
revoke select on public.blood_requests from anon;
drop policy if exists "anon public request preview" on public.blood_requests;
create or replace function public.get_public_requests()
returns table(id uuid,blood_group text,units int,city text,hospital text,needed_by date,urgency text,created_at timestamptz)
language sql stable security definer set search_path = public
as $$
  select r.id,r.blood_group,r.units,r.city,r.hospital,r.needed_by,r.urgency,r.created_at
  from public.blood_requests r where r.public_visible=true and r.status <> 'cancelled'
  order by r.created_at desc limit 6;
$$;
grant execute on function public.get_public_requests() to anon,authenticated;

-- Donor phone details are disclosed to a requester only after that donor responds to that request.
create or replace function public.get_request_donor_contacts(p_request_id uuid)
returns table(request_id uuid,donor_id uuid,donor_name text,donor_phone text,donor_city text,donor_blood_group text)
language plpgsql stable security definer set search_path = public
as $$
begin
  if not exists(select 1 from public.blood_requests r where r.id=p_request_id and r.requester_id=auth.uid()) then
    raise exception 'You can only view contacts for your own request';
  end if;
  return query
    select rr.request_id,p.id,p.full_name,p.phone,p.city,p.blood_group
    from public.request_responses rr join public.profiles p on p.id=rr.donor_id
    where rr.request_id=p_request_id and rr.status='interested';
end; $$;
grant execute on function public.get_request_donor_contacts(uuid) to authenticated;

-- Enforce that a donor can only respond to a request they are allowed to discover.
drop policy if exists "donor create own response" on public.request_responses;
create policy "donor create own response" on public.request_responses for insert to authenticated
with check (
  donor_id = auth.uid()
  and exists(select 1 from public.profiles p where p.id=auth.uid() and p.role='donor')
  and exists(
    select 1 from public.blood_requests r join public.profiles p on p.id=auth.uid()
    where r.id=request_id and r.status in ('pending','contacted')
      and r.blood_group=p.blood_group
      and (lower(r.city)=lower(p.city) or r.target_donor_id=auth.uid())
      and (r.target_donor_id is null or r.target_donor_id=auth.uid())
  )
);

-- A member cannot change their own role or verification flag; only an administrator can do that.
drop policy if exists "profile update self safe fields" on public.profiles;
create policy "profile update self safe fields" on public.profiles for update to authenticated
using (id = auth.uid() or public.is_admin())
with check (
  public.is_admin() or (
    id = auth.uid()
    and role = (select p.role from public.profiles p where p.id=auth.uid())
    and verified = (select p.verified from public.profiles p where p.id=auth.uid())
  )
);

-- Final request privacy model: members only read their own full request rows; donors use a safe RPC.
drop policy if exists "requests visible to relevant members" on public.blood_requests;
drop policy if exists "requester or admin reads full requests" on public.blood_requests;
create policy "requester or admin reads full requests" on public.blood_requests for select to authenticated
using (requester_id=auth.uid() or public.is_admin());

create or replace function public.get_donor_requests()
returns table(id uuid,target_donor_id uuid,blood_group text,units int,city text,area text,hospital text,needed_by date,urgency text,status public.request_status,created_at timestamptz)
language plpgsql stable security definer set search_path = public
as $$
declare donor public.profiles%rowtype;
begin
  select * into donor from public.profiles where profiles.id=auth.uid() and profiles.role='donor';
  if donor.id is null then raise exception 'Donor account required'; end if;
  return query
    select r.id,r.target_donor_id,r.blood_group,r.units,r.city,r.area,r.hospital,r.needed_by,r.urgency,r.status,r.created_at
    from public.blood_requests r
    where r.status in ('pending','contacted') and r.blood_group=donor.blood_group
      and ((r.target_donor_id is null and lower(r.city)=lower(donor.city)) or r.target_donor_id=donor.id)
    order by r.created_at desc;
end; $$;
grant execute on function public.get_donor_requests() to authenticated;

create or replace function public.respond_to_request(p_request_id uuid)
returns uuid language plpgsql security definer set search_path = public
as $$
declare donor public.profiles%rowtype; req public.blood_requests%rowtype; response_id uuid;
begin
  select * into donor from public.profiles where id=auth.uid() and role='donor';
  if donor.id is null then raise exception 'Donor account required'; end if;
  select * into req from public.blood_requests where id=p_request_id;
  if req.id is null or req.status not in ('pending','contacted') then raise exception 'This request is no longer open'; end if;
  if req.blood_group<>donor.blood_group or not ((req.target_donor_id is null and lower(req.city)=lower(donor.city)) or req.target_donor_id=donor.id) then
    raise exception 'This request does not match your donor profile';
  end if;
  if req.target_donor_id is not null and req.target_donor_id<>donor.id then raise exception 'This request is assigned to another donor'; end if;
  insert into public.request_responses(request_id,donor_id) values(req.id,donor.id) returning id into response_id;
  return response_id;
end; $$;
grant execute on function public.respond_to_request(uuid) to authenticated;

-- Donors cannot read/write the raw response table for other members; response insertion goes through the validated RPC.
drop policy if exists "donor create own response" on public.request_responses;
revoke insert on public.request_responses from authenticated;

-- Only reviewed demo donor profiles can receive/answer connection requests.
create or replace function public.get_donor_requests()
returns table(id uuid,target_donor_id uuid,blood_group text,units int,city text,area text,hospital text,needed_by date,urgency text,status public.request_status,created_at timestamptz)
language plpgsql stable security definer set search_path = public
as $$
declare donor public.profiles%rowtype;
begin
  select * into donor from public.profiles where profiles.id=auth.uid() and profiles.role='donor';
  if donor.id is null then raise exception 'Donor account required'; end if;
  if donor.verified is not true then return; end if;
  return query
    select r.id,r.target_donor_id,r.blood_group,r.units,r.city,r.area,r.hospital,r.needed_by,r.urgency,r.status,r.created_at
    from public.blood_requests r
    where r.status in ('pending','contacted') and r.blood_group=donor.blood_group
      and ((r.target_donor_id is null and lower(r.city)=lower(donor.city)) or r.target_donor_id=donor.id)
    order by r.created_at desc;
end; $$;

create or replace function public.respond_to_request(p_request_id uuid)
returns uuid language plpgsql security definer set search_path = public
as $$
declare donor public.profiles%rowtype; req public.blood_requests%rowtype; response_id uuid;
begin
  select * into donor from public.profiles where id=auth.uid() and role='donor';
  if donor.id is null then raise exception 'Donor account required'; end if;
  if donor.verified is not true then raise exception 'Your donor profile must be reviewed by an administrator before responding'; end if;
  select * into req from public.blood_requests where id=p_request_id;
  if req.id is null or req.status not in ('pending','contacted') then raise exception 'This request is no longer open'; end if;
  if req.blood_group<>donor.blood_group or not ((req.target_donor_id is null and lower(req.city)=lower(donor.city)) or req.target_donor_id=donor.id) then
    raise exception 'This request does not match your donor profile';
  end if;
  if req.target_donor_id is not null and req.target_donor_id<>donor.id then raise exception 'This request is assigned to another donor'; end if;
  insert into public.request_responses(request_id,donor_id) values(req.id,donor.id) returning id into response_id;
  return response_id;
end; $$;
