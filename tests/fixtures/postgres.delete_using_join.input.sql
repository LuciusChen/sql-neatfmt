delete from jobs using pending join allowed on pending.id=allowed.id where jobs.id=pending.id;
