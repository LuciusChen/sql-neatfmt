"""Check which rows the original SQL and sql-neatfmt --fix actually write."""

from __future__ import annotations

from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time
import unittest


FIXTURES = Path(__file__).parent / "fixtures"
SETUP = """
CREATE TEMPORARY TABLE jobs (id INT PRIMARY KEY, done INT, retry INT);
INSERT INTO jobs VALUES (1,0,0), (2,0,0), (3,0,0);
CREATE TEMPORARY TABLE events (id INT, job_id INT, status VARCHAR(20));
INSERT INTO events VALUES (1,1,'failed'), (2,2,'failed'), (3,2,'failed');
CREATE TEMPORARY TABLE allowed AS SELECT 2 AS id;
CREATE TEMPORARY TABLE pending AS SELECT id FROM jobs WHERE id < 3;
CREATE TEMPORARY TABLE archived_jobs (id INT PRIMARY KEY);
INSERT INTO archived_jobs VALUES (1);
"""
DONE = "SELECT id FROM jobs WHERE done=1 ORDER BY id;"
ARCHIVED = "SELECT id FROM archived_jobs ORDER BY id;"
RETRIED = "SELECT id FROM jobs WHERE retry=1 ORDER BY id;"


class WriteTests(unittest.TestCase):
    def test_sqlite(self) -> None:
        self.check_write("sqlite.update_retry", RETRIED, [2])
        self.check_write("sqlite.update_from_join", RETRIED, [2])

    def test_mysql(self) -> None:
        client = self.docker_client(
            ["-e", "MYSQL_ALLOW_EMPTY_PASSWORD=yes", "-e", "MYSQL_DATABASE=test", "mysql:8.0"],
            ["mysql", "-h127.0.0.1", "-uroot", "-NB", "test"],
        )
        self.check_write("mysql.update_limited", DONE, [3], client)
        self.check_write("mysql.update_using", DONE, [2], client)
        self.check_write("mysql.insert_alias_columns", ARCHIVED, [1, 2], client)

    def test_postgres(self) -> None:
        client = self.docker_client(
            ["-e", "POSTGRES_HOST_AUTH_METHOD=trust", "postgres:16"],
            ["psql", "-h127.0.0.1", "-U", "postgres", "-qAt", "-v", "ON_ERROR_STOP=1"],
        )
        self.check_write("postgres.delete_using_join", "SELECT id FROM jobs ORDER BY id;", [1, 3], client)
        self.check_write("postgres.update_alias_columns", DONE, [2], client)
        self.check_write("postgres.insert_limited", ARCHIVED, [1, 2], client)

    def docker_client(self, image: list[str], client: list[str]) -> list[str]:
        if os.getenv("SQL_NEATFMT_LIVE") != "1":
            self.skipTest("requires Docker")
        container = subprocess.check_output(
            ["docker", "run", "-d", "--rm", "--network", "none", *image], text=True
        ).strip()
        self.addCleanup(subprocess.check_output, ["docker", "rm", "-f", container])
        command = ["docker", "exec", "-i", container, *client]
        for _ in range(60):
            ready = subprocess.run(command, input="SELECT version();", capture_output=True, text=True)
            if ready.returncode == 0:
                print(ready.stdout.strip())
                return command
            time.sleep(1)
        self.fail(ready.stderr)

    def check_write(self, case: str, query: str, ids: list[int], client: list[str] | None = None) -> None:
        with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
            original = (FIXTURES / f"{case}.input.sql").read_text(encoding="utf-8")
            path = Path(tmp) / "jobs.sql"
            path.write_text(original, encoding="utf-8")
            subprocess.run(["sql-neatfmt", "--dialect", case.split(".")[0], "--fix", path], check=True)
            fixed = path.read_text(encoding="utf-8")
            self.assertNotEqual(original, fixed)
            for sql in (original, fixed):
                if client:
                    rows = subprocess.check_output(client, input=f"{SETUP}\n{sql}\n{query}", text=True)
                    self.assertEqual(ids, [int(row) for row in rows.splitlines()])
                else:
                    with closing(sqlite3.connect(":memory:")) as db:
                        db.executescript(SETUP + sql)
                        self.assertEqual(ids, [row[0] for row in db.execute(query)])
