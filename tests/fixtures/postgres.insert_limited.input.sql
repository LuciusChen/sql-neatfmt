insert into archived_jobs(id) select id from jobs where done=true order by id limit 100 on conflict(id) do nothing;
