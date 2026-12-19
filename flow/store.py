"""Isolated project-only MySQL 8.0 instance for saved experiments."""

import os
import socket
import hashlib
import time
import secrets
import subprocess
import json
from contextlib import contextmanager
from pathlib import Path
from . import DATA, ROOT
import pymysql
from .sim import sites

MYSQL = Path(os.getenv("CITYFLOW_MYSQL", r"D:\mysql\MySQL Server 8.0\bin\mysqld.exe"))
VERSION = "0.2.0"


class Store:
    def __init__(self):
        self.proc = None
        self.admin = {}
        self.client = {}

    def start(self):
        if not MYSQL.is_file():
            raise FileNotFoundError(
                "需 MySQL 8.0，请配置 CITYFLOW_MYSQL 或使用只读模式"
            )
        folder = DATA / "mysql"
        key = DATA / "admin.key"
        flags = [
            str(MYSQL),
            "--no-defaults",
            "--basedir=" + str(MYSQL.parent.parent),
            "--datadir=" + str(folder),
            "--bind-address=127.0.0.1",
            "--mysqlx=OFF",
            "--skip-log-bin",
            "--performance-schema=OFF",
            "--innodb-buffer-pool-size=48M",
            "--innodb-log-file-size=12M",
            "--log-error=" + str(DATA / "mysql.log"),
        ]
        if not folder.exists():
            secret = secrets.token_hex(20)
            key.write_text(secret, encoding="ascii")
            sql = DATA / "first.sql"
            sql.write_text(
                "ALTER USER 'root'@'localhost' IDENTIFIED WITH mysql_native_password BY '"
                + secret
                + "';\n",
                encoding="ascii",
            )
            try:
                subprocess.run(
                    flags + ["--initialize-insecure", "--init-file=" + str(sql)],
                    check=True,
                )
            finally:
                sql.unlink(missing_ok=True)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.admin = dict(
            host="127.0.0.1",
            port=port,
            user="root",
            password=key.read_text(encoding="ascii").strip(),
            charset="utf8mb4",
            connect_timeout=3,
        )
        self.proc = subprocess.Popen(flags + [f"--port={port}"])
        for it in range(100):
            if self.proc.poll() is not None:
                raise RuntimeError("MySQL 启动失败，检查 data/mysql.log")
            try:
                conn = pymysql.connect(**self.admin)
                break
            except pymysql.OperationalError as e:
                if e.args[0] not in (2003, 2013):
                    raise
                time.sleep(0.2)
        else:
            raise TimeoutError("MySQL 启动超时")
        password = secrets.token_hex(18)
        with conn:
            c = conn.cursor()
            c.execute("SELECT @@datadir")
            assert Path(c.fetchone()[0]).resolve() == folder.resolve()
            c.execute("CREATE DATABASE IF NOT EXISTS cityflow CHARACTER SET utf8mb4")
            c.execute("USE cityflow")
            for stmt in (
                (ROOT / "sql" / "schema.sql").read_text(encoding="utf8").split(";")
            ):
                if stmt.strip():
                    c.execute(stmt)
            c.execute(
                "CREATE USER IF NOT EXISTS analyst@localhost IDENTIFIED WITH mysql_native_password BY %s",
                (password,),
            )
            c.execute(
                "ALTER USER analyst@localhost IDENTIFIED WITH mysql_native_password BY %s",
                (password,),
            )
            c.execute("GRANT SELECT, INSERT ON cityflow.* TO analyst@localhost")
        self.client = {
            **self.admin,
            "user": "analyst",
            "password": password,
            "database": "cityflow",
        }
        print(f"CityFlow MySQL localhost:{port}", flush=True)

    def stop(self):
        if self.proc and self.proc.poll() is None:
            with pymysql.connect(**self.admin) as conn:
                conn.cursor().execute("SHUTDOWN")
            self.proc.wait(timeout=20)

    @contextmanager
    def cursor(self):
        with pymysql.connect(**self.client) as conn:
            with conn.cursor() as c:
                yield c
            conn.commit()

    def save(self, label, run):
        scenario = json.dumps(run["config"], sort_keys=True)
        digest = hashlib.sha256((VERSION + scenario).encode()).hexdigest()
        with self.cursor() as c:
            c.execute(
                "INSERT INTO experiments(created_at,label,scenario,signature,engine_version) VALUES(NOW(),%s,%s,%s,%s)",
                (label, scenario, digest, VERSION),
            )
            eid = c.lastrowid
            for k, r in enumerate(run["policies"]):
                c.execute(
                    "INSERT INTO outcomes VALUES(%s,%s,%s,%s,%s,%s,%s)",
                    (
                        eid,
                        k,
                        r["requests"],
                        r["miss"],
                        r["blocked"],
                        r["frames"][-1][-1],
                        r["moved"],
                    ),
                )
                c.executemany(
                    "INSERT INTO station_outcomes VALUES("
                    + ",".join(["%s"] * 10)
                    + ")",
                    [(eid, k, s["id"], *row) for s, row in zip(sites, r["sites"][-1])],
                )
                if r["jobs"]:
                    c.executemany(
                        "INSERT INTO transfers VALUES(" + ",".join(["%s"] * 14) + ")",
                        [
                            (
                                eid,
                                k,
                                j,
                                *row[:2],
                                *(sites[idx]["id"] for idx in row[2:5]),
                                *row[5:],
                            )
                            for j, row in enumerate(r["jobs"])
                        ],
                    )
        return eid

    def history(self):
        with self.cursor() as c:
            c.execute("""SELECT e.id,e.label,e.created_at,e.scenario,e.engine_version,b.miss,r.miss,p.miss,p.blocked,p.meters
            FROM experiments e JOIN outcomes b ON b.experiment=e.id AND b.policy=0
            JOIN outcomes r ON r.experiment=e.id AND r.policy=1
            JOIN outcomes p ON p.experiment=e.id AND p.policy=2 ORDER BY e.id DESC LIMIT 100""")
            return [
                dict(
                    id=i,
                    label=label,
                    created=str(t),
                    config=json.loads(cfg),
                    version=v,
                    base=b,
                    react=r,
                    miss=p,
                    blocked=f,
                    km=round(m / 1000, 2),
                )
                for i, label, t, cfg, v, b, r, p, f, m in c.fetchall()
            ]

    def diffs(self):
        with self.cursor() as c:
            c.execute((ROOT / "sql" / "compare.sql").read_text(encoding="utf8"))
            return [list(v) for v in c.fetchall()]
