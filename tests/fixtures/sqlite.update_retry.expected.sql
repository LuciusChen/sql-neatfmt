UPDATE jobs
SET retry = 1
WHERE EXISTS (SELECT 1 FROM events WHERE events.job_id = jobs.id AND events.status = 'failed' ORDER BY events.id LIMIT 1 OFFSET 1);
