update jobs as j set retry=1 from failures f join retry_policy p on f.code=p.code where j.id=f.job_id and p.enabled=1;
