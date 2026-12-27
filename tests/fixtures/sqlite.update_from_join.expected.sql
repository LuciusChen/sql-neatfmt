UPDATE jobs AS j
SET retry = 1
FROM failures AS f JOIN retry_policy AS p ON f.code = p.code
WHERE j.id = f.job_id
  AND p.enabled = 1;
