"""Exercise sql-neatfmt --fix against SQLite and, with SQL_NEATFMT_LIVE=1, Docker."""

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
CREATE TEMPORARY TABLE failures (job_id INT, code INT);
INSERT INTO failures VALUES (1, 400), (2, 503);
CREATE TEMPORARY TABLE retry_policy AS SELECT 503 AS code, 1 AS enabled;
"""
RETRY = (
    "UPDATE jobs SET retry = 1 WHERE EXISTS ("
    "SELECT 1 FROM events WHERE events.job_id = jobs.id AND events.status = 'failed' "
    "ORDER BY events.id LIMIT 1 OFFSET 1);"
)
DONE = "SELECT id FROM jobs WHERE done=1 ORDER BY id;"
ARCHIVED = "SELECT id FROM archived_jobs ORDER BY id;"
RETRIED = "SELECT id FROM jobs WHERE retry=1 ORDER BY id;"
CASES = {
    "sqlite": [("update_from_join", RETRIED, [2])],
    "mysql": [
        ("update_limited", DONE, [3]),
        ("update_using", DONE, [2]),
        ("insert_alias_columns", ARCHIVED, [2]),
    ],
    "postgres": [
        ("delete_using_join", "SELECT id FROM jobs ORDER BY id;", [1, 3]),
        ("update_alias_columns", DONE, [2]),
        ("insert_limited", ARCHIVED, list(range(1, 101))),
    ],
}


def read_ids(setup: str, sql: str, query: str, command: list[str] | None) -> list[int]:
    # A new session gives the original and the formatted SQL identical data.
    if command:
        data = subprocess.check_output(command, input=f"{setup}\n{sql}\n{query}", text=True)
        return [int(row) for row in data.splitlines()]
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(setup)
        db.execute(sql)
        return [row[0] for row in db.execute(query)]


class WriteTests(unittest.TestCase):
    def test_sqlite(self) -> None:
        self.check_writes("sqlite")

    @unittest.skipUnless(os.getenv("SQL_NEATFMT_LIVE") == "1", "requires Docker")
    def test_mysql_and_postgres(self) -> None:
        for dialect, image, client in (
            ("mysql", ["-e", "MYSQL_ALLOW_EMPTY_PASSWORD=yes", "-e", "MYSQL_DATABASE=test", "mysql:8.0"],
             ["mysql", "-h127.0.0.1", "-uroot", "-NB", "test"]),
            ("postgres", ["-e", "POSTGRES_HOST_AUTH_METHOD=trust", "postgres:16"],
             ["psql", "-h127.0.0.1", "-U", "postgres", "-qAt", "-v", "ON_ERROR_STOP=1"]),
        ):
            with self.subTest(dialect=dialect):
                container = subprocess.check_output(
                    ["docker", "run", "-d", "--rm", "--network", "none", *image], text=True
                ).strip()
                self.addCleanup(subprocess.check_output, ["docker", "rm", "-f", container])
                command = ["docker", "exec", "-i", container, *client]
                for _ in range(60):
                    ready = subprocess.run(command, input="SELECT version();", capture_output=True, text=True)
                    if ready.returncode == 0:
                        print(f"{dialect}: {ready.stdout.strip()}")
                        break
                    time.sleep(1)
                else:
                    self.fail(ready.stderr)
                self.check_writes(dialect, command)

    def check_writes(self, dialect: str, command: list[str] | None = None) -> None:
        for name, inspect, ids in [*CASES[dialect], ("retry", RETRIED, [2])]:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as tmp:
                fixture = FIXTURES / f"{dialect}.{name}.input.sql"
                sql = RETRY if name == "retry" else fixture.read_text(encoding="utf-8")
                path = Path(tmp) / "jobs.sql"
                path.write_text(sql, encoding="utf-8")
                subprocess.run(["sql-neatfmt", "--dialect", dialect, "--fix", path], check=True)
                fixed = path.read_text(encoding="utf-8")
                setup = SETUP
                if name == "insert_limited":
                    # Exercise both the 100-row limit and the existing archive key.
                    setup += """
                        ALTER TABLE jobs ALTER COLUMN done TYPE BOOLEAN USING true;
                        INSERT INTO jobs SELECT generate_series(4, 101), true, 0;
                        INSERT INTO archived_jobs VALUES (1);
                    """
                self.assertEqual(ids, read_ids(setup, sql, inspect, command))
                self.assertEqual(ids, read_ids(setup, fixed, inspect, command))
                self.assertNotEqual(sql, fixed)
