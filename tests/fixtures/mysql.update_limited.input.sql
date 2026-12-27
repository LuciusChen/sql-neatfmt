update jobs set done=1 where done=0 order by id desc limit 1;
