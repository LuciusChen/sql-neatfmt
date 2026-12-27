update jobs set retry=1 where exists (select 1 from events where events.job_id=jobs.id and events.status='failed' order by events.id limit 1 offset 1);
