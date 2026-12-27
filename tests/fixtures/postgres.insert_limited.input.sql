insert into archived_jobs(id) select id from jobs where done=0 order by id limit 2 on conflict(id) do nothing;
