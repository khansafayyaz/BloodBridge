-- Migration: approved proposal requirements FR-04, FR-07, FR-15 (deactivation), FR-16, FR-17.
-- Apply AFTER 20261216100000_request_integrity.sql. Idempotent. NOT applied to the production project.
-- The donation interval is a configurable, preliminary *platform* filter from the proposal (fictional 56-day sample);
-- it is not a medical eligibility decision.

-- ---------------------------------------------------------------------------------------------------------------
-- New profile columns
alter table public.profiles add column if not exists is_active boolean not null default true;          -- FR-17
alter table public.profiles add column if not exists account_disabled boolean not null default false;  -- FR-15
alter table public.profiles add column if not exists consent_at timestamptz;                           -- FR-16

-- Members may not change their own role, review flag, admin-controlled status or consent record.
drop policy if exists "profile update self safe fields" on public.profiles;
create policy "profile update self safe fields" on public.profiles for update to authenticated
using (id = auth.uid() or public.is_admin())
with check (
  public.is_admin() or (
    id = auth.uid()
    and role = (select p.role from public.profiles p where p.id = auth.uid())
    and verified = (select p.verified from public.profiles p where p.id = auth.uid())
    and account_disabled = (select p.account_disabled from public.profiles p where p.id = auth.uid())
    and consent_at is not distinct from (select p.consent_at from public.profiles p where p.id = auth.uid())
  )
);

-- Disabled accounts cannot create requests (FR-15).
drop policy if exists "requesters create own requests" on public.blood_requests;
create policy "requesters create own requests" on public.blood_requests for insert to authenticated
with check (requester_id = auth.uid() and exists(
  select 1 from public.profiles p where p.id = auth.uid() and p.role = 'requester' and not p.account_disabled));

-- ---------------------------------------------------------------------------------------------------------------
-- FR-07: configurable donation interval
create table if not exists public.app_settings (
  key text primary key,
  value jsonb not null,
  updated_at timestamptz not null default now()
);
alter table public.app_settings enable row level security;
insert into public.app_settings (key, value) values ('donation_interval_days', '56') on conflict (key) do nothing;

drop policy if exists "settings readable by members" on public.app_settings;
create policy "settings readable by members" on public.app_settings for select to authenticated using (true);
drop policy if exists "settings managed by admin" on public.app_settings;
create policy "settings managed by admin" on public.app_settings for update to authenticated
using (public.is_admin())
with check (public.is_admin());
grant select, update on public.app_settings to authenticated;

alter table public.app_settings drop constraint if exists donation_interval_range;
alter table public.app_settings add constraint donation_interval_range check (
  key <> 'donation_interval_days'
  or (jsonb_typeof(value) = 'number' and (value #>> '{}')::numeric between 1 and 365));

create or replace function public.donation_interval_days()
returns int language sql stable security definer set search_path = public
as $$ select coalesce((select (value #>> '{}')::int from public.app_settings where key = 'donation_interval_days'), 56) $$;

-- True when the donor's most recent recorded donation is fewer than N days ago (55 of 56 -> true; 56 -> false).
create or replace function public.within_donation_interval(p_donor uuid)
returns boolean language sql stable security definer set search_path = public
as $$
  select exists(
    select 1 from public.donation_history h
    where h.donor_id = p_donor and h.donation_date > current_date - public.donation_interval_days())
$$;
-- Internal helper: other members must not learn anyone's donation dates.
revoke execute on function public.within_donation_interval(uuid) from public, anon, authenticated;

create or replace function public.my_donation_status()
returns table(last_donation_date date, interval_days int, next_eligible_date date, within_interval boolean)
language sql stable security definer set search_path = public
as $$
  select last_date, public.donation_interval_days(),
         case when last_date is null then null else last_date + public.donation_interval_days() end,
         coalesce(last_date > current_date - public.donation_interval_days(), false)
  from (select max(donation_date) as last_date from public.donation_history where donor_id = auth.uid()) s
$$;
grant execute on function public.my_donation_status() to authenticated;

-- A donor is matchable when reviewed, active, not disabled and outside the donation interval.
create or replace function public.donor_is_matchable(p public.profiles)
returns boolean language sql stable security definer set search_path = public
as $$ select p.role = 'donor' and p.verified and p.is_active and not p.account_disabled
             and not public.within_donation_interval(p.id) $$;
revoke execute on function public.donor_is_matchable(public.profiles) from public, anon, authenticated;

create or replace function public.get_donor_directory()
returns table(id uuid, full_name text, blood_group text, city text, area text, availability boolean, verified boolean)
language plpgsql stable security definer set search_path = public
as $$
begin
  if auth.uid() is null then raise exception 'Authentication required'; end if;
  if not exists(select 1 from public.profiles p where p.id=auth.uid() and (p.role='requester' or p.role='admin')) then
    return;
  end if;
  return query select p.id, p.full_name, p.blood_group, p.city, p.area, p.availability, p.verified
    from public.profiles p where p.role = 'donor' and public.donor_is_matchable(p);
end; $$;

create or replace function public.notify_matching_donors()
returns trigger language plpgsql security definer set search_path = public
as $$
begin
  insert into public.notifications(user_id, title, message)
  select p.id, 'Potential blood request', new.blood_group || ' request in ' || new.city || '. Open Blood Requests to review.'
  from public.profiles p
  where p.role = 'donor' and p.blood_group = new.blood_group and p.availability = true and p.id <> new.requester_id
    and public.donor_is_matchable(p)
    and ((new.target_donor_id is null and lower(p.city) = lower(new.city)) or p.id = new.target_donor_id);
  return new;
end; $$;

create or replace function public.get_donor_requests()
returns table(id uuid, target_donor_id uuid, blood_group text, units int, city text, area text, hospital text,
              needed_by date, urgency text, status public.request_status, created_at timestamptz)
language plpgsql stable security definer set search_path = public
as $$
declare donor public.profiles%rowtype;
begin
  select * into donor from public.profiles where profiles.id = auth.uid() and profiles.role = 'donor';
  if donor.id is null then raise exception 'Donor account required'; end if;
  if not public.donor_is_matchable(donor) then return; end if;
  return query
    select r.id, r.target_donor_id, r.blood_group, r.units, r.city, r.area, r.hospital, r.needed_by, r.urgency, r.status, r.created_at
    from public.blood_requests r
    where r.status in ('pending','contacted') and r.blood_group = donor.blood_group
      and ((r.target_donor_id is null and lower(r.city) = lower(donor.city)) or r.target_donor_id = donor.id)
    order by r.created_at desc;
end; $$;

create or replace function public.respond_to_request(p_request_id uuid)
returns uuid language plpgsql security definer set search_path = public
as $$
declare donor public.profiles%rowtype; req public.blood_requests%rowtype; response_id uuid;
begin
  select * into donor from public.profiles where id = auth.uid() and role = 'donor';
  if donor.id is null then raise exception 'Donor account required'; end if;
  if donor.verified is not true then raise exception 'Your donor profile must be reviewed by an administrator before responding'; end if;
  if donor.account_disabled or not donor.is_active then raise exception 'Your donor profile is not active'; end if;
  if public.within_donation_interval(donor.id) then
    raise exception 'Your last recorded donation is within the % day interval used by this platform', public.donation_interval_days();
  end if;
  select * into req from public.blood_requests where id = p_request_id;
  if req.id is null or req.status not in ('pending','contacted') then raise exception 'This request is no longer open'; end if;
  if req.blood_group <> donor.blood_group or not ((req.target_donor_id is null and lower(req.city) = lower(donor.city)) or req.target_donor_id = donor.id) then
    raise exception 'This request does not match your donor profile';
  end if;
  if req.target_donor_id is not null and req.target_donor_id <> donor.id then raise exception 'This request is assigned to another donor'; end if;
  insert into public.request_responses(request_id, donor_id) values (req.id, donor.id) returning id into response_id;
  return response_id;
end; $$;

-- ---------------------------------------------------------------------------------------------------------------
-- FR-16: record consent at registration (the signup form sends consent = true).
create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path = public
as $$
declare chosen_role public.member_role;
begin
  chosen_role := case when new.raw_user_meta_data->>'role' = 'donor' then 'donor'::public.member_role else 'requester'::public.member_role end;
  insert into public.profiles(id, full_name, phone, city, area, role, blood_group, age, relationship, consent_at)
  values (
    new.id,
    coalesce(nullif(new.raw_user_meta_data->>'full_name',''), split_part(new.email,'@',1)),
    coalesce(new.raw_user_meta_data->>'phone',''),
    coalesce(new.raw_user_meta_data->>'city',''),
    coalesce(new.raw_user_meta_data->>'area',''),
    chosen_role,
    nullif(new.raw_user_meta_data->>'blood_group',''),
    nullif(new.raw_user_meta_data->>'age','')::int,
    coalesce(new.raw_user_meta_data->>'relationship',''),
    case when new.raw_user_meta_data->>'consent' = 'true' then now() end
  );
  return new;
end; $$;

-- ---------------------------------------------------------------------------------------------------------------
-- FR-04: one donor per normalised contact number (e.g. 0300-0000001 and +92 300 0000001 are the same number).
create or replace function public.normalize_phone(p text)
returns text language sql immutable set search_path = public
as $$
  select case
    when d = '' then ''
    when d like '0092%' then substr(d, 3)
    when d like '0%' and length(d) = 11 then '92' || substr(d, 2)
    else d end
  from (select regexp_replace(coalesce(p, ''), '[^0-9]', '', 'g') as d) s
$$;

create or replace function public.guard_duplicate_donor_phone()
returns trigger language plpgsql security definer set search_path = public
as $$
begin
  if new.role = 'donor' and public.normalize_phone(new.phone) <> '' and exists(
       select 1 from public.profiles p
       where p.id <> new.id and p.role = 'donor' and public.normalize_phone(p.phone) = public.normalize_phone(new.phone)) then
    raise exception 'A donor with this contact number is already registered.' using errcode = '23505';
  end if;
  return new;
end; $$;

drop trigger if exists profiles_unique_donor_phone on public.profiles;
create trigger profiles_unique_donor_phone before insert or update of phone, role on public.profiles
for each row execute procedure public.guard_duplicate_donor_phone();
