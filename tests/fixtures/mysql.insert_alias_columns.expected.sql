INSERT INTO archived_jobs (id)
SELECT batch.job_id
FROM (SELECT id
      FROM jobs
      WHERE done = 0
        AND id IN (SELECT job_id FROM events WHERE status = 'failed')
      ORDER BY id DESC
      LIMIT 1) batch(job_id);
