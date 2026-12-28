UPDATE jobs
    JOIN allowed USING (id)
SET done = 1;
