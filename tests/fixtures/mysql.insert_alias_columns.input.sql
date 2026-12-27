insert into archived_jobs(id) select batch.job_id from (select id from jobs where done = 0 and id in (select job_id from events where status = 'failed') order by id desc limit 1) as batch(job_id);
