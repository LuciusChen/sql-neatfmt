update jobs as j set done=1 from (select id, job_id from events order by id desc limit 1) as recent(event_id, id) where j.id=recent.id;
