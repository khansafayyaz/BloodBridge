-- Migration: request and profile integrity rules (DEF-06, DEF-09, DEF-11)
-- Apply AFTER supabase/schema.sql. Idempotent. Review docs/qa/SECURITY_ASSESSMENT.md (migration section)
-- before applying to any shared project; it has NOT been applied to the production project.

-- DEF-06: request status transitions (FR-10) and immutable ownership columns.
--   pending   -> contacted | fulfilled | cancelled
--   contacted -> fulfilled | cancelled
--   fulfilled, cancelled are terminal.
create or replace function public.guard_blood_request_update()
returns trigger language plpgsql set search_path = public
as $$
begin
  if new.status is distinct from old.status then
    if old.status in ('fulfilled', 'cancelled') then
      raise exception 'This request is already %; its status can no longer change.', old.status
        using errcode = 'P0001';
    end if;
    if old.status = 'contacted' and new.status = 'pending' then
      raise exception 'A contacted request cannot return to pending.' using errcode = 'P0001';
    end if;
  end if;
  -- Members (auth.uid() set) other than administrators may not reassign a request.
  if auth.uid() is not null and not public.is_admin()
     and (new.requester_id is distinct from old.requester_id
          or new.target_donor_id is distinct from old.target_donor_id) then
    raise exception 'The requester and target donor of a request cannot be changed.' using errcode = 'P0001';
  end if;
  return new;
end; $$;

drop trigger if exists blood_request_guard_update on public.blood_requests;
create trigger blood_request_guard_update before update on public.blood_requests
for each row execute procedure public.guard_blood_request_update();

-- DEF-09: at most one open direct request per requester/donor pair.
-- Pre-check before applying to an existing database (must return no rows):
--   select requester_id, target_donor_id, count(*) from public.blood_requests
--   where target_donor_id is not null and status in ('pending','contacted')
--   group by 1, 2 having count(*) > 1;
create unique index if not exists blood_requests_one_open_direct_idx
  on public.blood_requests (requester_id, target_donor_id)
  where target_donor_id is not null and status in ('pending', 'contacted');

-- DEF-11: donor age range already presented by the signup form (18-65). NOT VALID: existing rows are not
-- re-checked, new and updated donor rows are.
alter table public.profiles drop constraint if exists donor_age_range;
alter table public.profiles add constraint donor_age_range
  check (role <> 'donor' or age is null or age between 18 and 65) not valid;
