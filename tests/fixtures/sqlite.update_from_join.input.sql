update jobs as j set retry=1 from pending p join allowed a on p.id=a.id where j.id=p.id;
