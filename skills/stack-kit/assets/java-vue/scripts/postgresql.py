"""Verify PostgreSQL migrations, repository, idempotent writes and recovery in a temporary cluster."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.client import HTTPConnection
import json
import secrets
import socket
import subprocess
import threading
from collections.abc import Iterator
from tempfile import TemporaryDirectory
from pathlib import Path

from smoke import ROOT, isolated_env, java_command, wait_for_port

JAR = ROOT / "target/exhibit-catalog-postgresql.jar"


@contextmanager
def running_app(directory: Path, settings: dict[str, str], *args: str) -> Iterator[int]:
    output = directory / "application.log"
    with output.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            java_command(JAR) + ["--spring.profiles.active=postgresql", *args],
            cwd=directory,
            env={**isolated_env(), **settings},
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            yield wait_for_port(process, output)
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def request(
    port: int, method: str, path: str, body: object = None, headers: dict[str, str] | None = None
) -> tuple[int, str, bytes]:
    connection = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        payload = json.dumps(body).encode("utf-8") if body is not None else None
        merged = {"Content-Type": "application/json"} if payload is not None else {}
        merged.update(headers or {})
        connection.request(method, path, body=payload, headers=merged)
        response = connection.getresponse()
        mime = response.getheader("Content-Type", "").split(";", 1)[0]
        return response.status, mime, response.read()
    finally:
        connection.close()


def verify(directory: Path, port: int, password: str) -> None:
    def sql(database: str, *args: str) -> str:
        result = subprocess.run(
            [
                "psql",
                "-XAt",
                "-v",
                "ON_ERROR_STOP=1",
                "-h",
                str(directory),
                "-p",
                str(port),
                "-U",
                "fixture",
                "-d",
                database,
                *args,
            ],
            check=True,
            text=True,
            capture_output=True,
            env=isolated_env(),
        )
        return result.stdout.strip()

    sql("postgres", "-f", str(ROOT / "postgresql/verify.sql"))
    history = "SELECT version FROM flyway_schema_history WHERE success ORDER BY installed_rank"
    for name in ("fresh", "upgrade"):
        sql("postgres", "-c", f"CREATE DATABASE {name}")
        settings = {
            "APP_DB_URL": f"jdbc:postgresql://127.0.0.1:{port}/{name}",
            "APP_DB_USER": "fixture",
            "APP_DB_PASSWORD": password,
        }
        if name == "upgrade":
            with running_app(directory, settings, "--spring.flyway.target=1"):
                pass
            if sql(name, "-c", history) != "001":
                raise RuntimeError("Expected only V001")
            sql(name, "-c", "INSERT INTO exhibit_label(title,published) VALUES ('demo',true)")
        with running_app(directory, settings):
            pass
        if sql(name, "-c", history) != "001\n002\n003":
            raise RuntimeError("Unexpected Flyway history")
        if name == "upgrade" and sql(name, "-c", "SELECT visibility FROM exhibit_label") != "public":
            raise RuntimeError("Missing visibility backfill")

    upgrade_settings = {
        "APP_DB_URL": f"jdbc:postgresql://127.0.0.1:{port}/upgrade",
        "APP_DB_USER": "fixture",
        "APP_DB_PASSWORD": password,
    }
    sql("upgrade", "-c", "UPDATE flyway_schema_history SET checksum = checksum + 1 WHERE version = '002'")
    checksum_failure = subprocess.run(
        java_command(JAR) + ["--spring.profiles.active=postgresql"],
        cwd=directory,
        env={**isolated_env(), **upgrade_settings},
        timeout=35,
        text=True,
        capture_output=True,
    )
    if (
        checksum_failure.returncode == 0
        or "checksum mismatch" not in (checksum_failure.stdout + checksum_failure.stderr).lower()
    ):
        raise RuntimeError("Migration checksum mismatch was not rejected")

    broken_migrations = directory / "broken-migrations"
    broken_migrations.mkdir()
    (broken_migrations / "V001__broken.sql").write_text(
        "CREATE TABLE broken_table (id bigint);\nINSERT INTO missing_table VALUES (1);\n", encoding="utf-8"
    )
    sql("postgres", "-c", "CREATE DATABASE broken")
    broken_settings = {
        "APP_DB_URL": f"jdbc:postgresql://127.0.0.1:{port}/broken",
        "APP_DB_USER": "fixture",
        "APP_DB_PASSWORD": password,
    }
    migration_failure = subprocess.run(
        java_command(JAR)
        + ["--spring.profiles.active=postgresql", f"--spring.flyway.locations=filesystem:{broken_migrations}"],
        cwd=directory,
        env={**isolated_env(), **broken_settings},
        timeout=35,
        text=True,
        capture_output=True,
    )
    if migration_failure.returncode == 0 or "Migration" not in migration_failure.stdout + migration_failure.stderr:
        raise RuntimeError("Failed migration did not abort startup")
    leftover = sql("broken", "-c", "SELECT count(*) FROM information_schema.tables WHERE table_name = 'broken_table'")
    if leftover != "0":
        raise RuntimeError("Failed migration left a partially applied table")

    settings = {
        "APP_DB_URL": f"jdbc:postgresql://127.0.0.1:{port}/fresh",
        "APP_DB_USER": "fixture",
        "APP_DB_PASSWORD": password,
    }
    sql(
        "fresh",
        "-c",
        "INSERT INTO exhibit_label(title,published,visibility) "
        "VALUES ('蓝色立方体',true,'public'),('纸月亮',false,'draft')",
    )
    with running_app(directory, settings) as app_port:
        status, _, health = request(app_port, "GET", "/actuator/health")
        if status != 200 or json.loads(health).get("status") != "UP":
            raise RuntimeError("PostgreSQL health check failed")
        status, mime, body = request(app_port, "GET", "/api/exhibits?q=%E8%93%9D%E8%89%B2")
        items = json.loads(body).get("items", []) if status == 200 else []
        if status != 200 or mime != "application/json" or [item["title"] for item in items] != ["蓝色立方体"]:
            raise RuntimeError("Repository search did not return only the published exhibit")

        subprocess.run(
            ["node", str(ROOT / "web" / "contract-postgresql.ts"), f"http://127.0.0.1:{app_port}"],
            check=True,
            timeout=90,
        )

        key = "idem-key-0001"
        payload = {"title": "幂等展品", "published": True}
        first_status, _, first_body = request(app_port, "POST", "/api/exhibits", payload, {"Idempotency-Key": key})
        first = json.loads(first_body)
        replay_status, _, replay_body = request(app_port, "POST", "/api/exhibits", payload, {"Idempotency-Key": key})
        if first_status != 201 or replay_status != 200 or json.loads(replay_body) != first:
            raise RuntimeError("Repeated request did not replay the original receipt")
        if sql("fresh", "-c", f"SELECT count(*) FROM exhibit_label WHERE request_key = '{key}'") != "1":
            raise RuntimeError("Idempotency key produced more than one row")

        missing_status, missing_mime, missing_body = request(app_port, "POST", "/api/exhibits", payload)
        if (
            missing_status != 400
            or missing_mime != "application/problem+json"
            or json.loads(missing_body).get("status") != 400
        ):
            raise RuntimeError("Missing idempotency key did not return ProblemDetail")

        concurrent_key = "concurrent-key-1"
        barrier = threading.Barrier(8)

        def send(worker: int) -> tuple[int, str]:
            barrier.wait(timeout=10)
            write_status, write_mime, raw = request(
                app_port,
                "POST",
                "/api/exhibits",
                {"title": "并发展品", "published": True},
                {"Idempotency-Key": concurrent_key},
            )
            return write_status, json.loads(raw).get("id", "")

        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(send, range(8)))
        ids = {item_id for _, item_id in outcomes}
        statuses = [status for status, _ in outcomes]
        if len(ids) != 1 or "" in ids or statuses.count(201) != 1 or statuses.count(200) != 7:
            raise RuntimeError("Concurrent retries did not share one created row")
        if sql("fresh", "-c", f"SELECT count(*) FROM exhibit_label WHERE request_key = '{concurrent_key}'") != "1":
            raise RuntimeError("Concurrent retries created duplicate rows")

    dump = directory / "backup.dump"
    subprocess.run(
        ["pg_dump", "-h", str(directory), "-p", str(port), "-U", "fixture", "-d", "fresh", "-Fc", "-f", str(dump)],
        check=True,
        env=isolated_env(),
    )
    sql("postgres", "-c", "CREATE DATABASE restored")
    subprocess.run(
        [
            "pg_restore",
            "--no-owner",
            "--no-privileges",
            "-h",
            str(directory),
            "-p",
            str(port),
            "-U",
            "fixture",
            "-d",
            "restored",
            str(dump),
        ],
        check=True,
        env=isolated_env(),
    )
    snapshot = (
        "SELECT coalesce(string_agg(id::text || ':' || title || ':' || visibility || ':' || "
        "coalesce(request_key, '-'), '|' ORDER BY id), '') FROM exhibit_label"
    )
    restored_rows = sql("restored", "-c", snapshot)
    if not restored_rows or restored_rows != sql("fresh", "-c", snapshot):
        raise RuntimeError("Restored backup differs from the source database")
    print("PostgreSQL migrations, repository, idempotent writes and recovery drill verified.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    with TemporaryDirectory(dir="/tmp" if Path("/tmp").is_dir() else None) as tmp:
        directory = Path(tmp)
        command = java_command(JAR) + ["--spring.profiles.active=postgresql"]
        result = subprocess.run(command, cwd=directory, env=isolated_env(), timeout=35, text=True, capture_output=True)
        if result.returncode == 0 or "APP_DB_URL" not in result.stdout + result.stderr:
            raise RuntimeError("Missing database settings did not produce the expected failure")
        password = secrets.token_hex(24)
        secret = directory / "password"
        secret.write_text(password, encoding="utf-8")
        cluster = directory / "data"
        subprocess.run(
            [
                "initdb",
                "--locale=C",
                "--encoding=UTF8",
                "-D",
                str(cluster),
                "-U",
                "fixture",
                "--auth-local=trust",
                "--auth-host=scram-sha-256",
                "--pwfile",
                str(secret),
            ],
            check=True,
            env=isolated_env(),
            stdout=subprocess.DEVNULL,
        )
        secret.unlink()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        control = ["pg_ctl", "-D", str(cluster)]
        subprocess.run(
            [*control, "-l", str(directory / "postgres.log"), "-o", f"-h 127.0.0.1 -k {directory} -p {port}", "start"],
            check=True,
            env={**isolated_env(), "LC_ALL": "C"},
        )
        try:
            verify(directory, port, password)
        finally:
            subprocess.run([*control, "stop"], check=True, env=isolated_env())


if __name__ == "__main__":
    main()
