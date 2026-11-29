-- Run only after configuring Supabase Auth and verifying the intended project.
-- The first path segment must be the authenticated user's UUID.
-- This script does not connect the application to Supabase by itself.
begin;
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('visa-documents', 'visa-documents', false, 10485760,
        array['application/pdf', 'image/png', 'image/jpeg'])
on conflict (id) do nothing;

do $$
begin
  if exists (select 1 from storage.buckets where id = 'visa-documents' and public) then
    raise exception 'visa-documents bucket already exists and is public; review it before proceeding';
  end if;
end $$;

create policy "visa_owner_select" on storage.objects for select to authenticated
using (bucket_id = 'visa-documents' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "visa_owner_insert" on storage.objects for insert to authenticated
with check (bucket_id = 'visa-documents' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "visa_owner_delete" on storage.objects for delete to authenticated
using (bucket_id = 'visa-documents' and (storage.foldername(name))[1] = (select auth.uid())::text);
commit;
