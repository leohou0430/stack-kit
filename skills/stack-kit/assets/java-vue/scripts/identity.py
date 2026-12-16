"""Verify synthetic JWT authentication and per-subject authorization in the identity slice."""

import argparse
import base64
from contextlib import contextmanager
from http.client import HTTPConnection
import hashlib
import hmac
import json
import secrets
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory

from smoke import ROOT, isolated_env, java_command, wait_for_port

JAR = ROOT / "target/exhibit-catalog-identity.jar"


@contextmanager
def running_app(directory: Path, settings: dict[str, str]) -> Iterator[int]:
    output = directory / "application.log"
    with output.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            java_command(JAR) + ["--spring.profiles.active=identity"],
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


def token(secret: str, subject: str, expires_in: int = 300) -> str:
    def encode(value: object) -> str:
        raw = json.dumps(value, separators=(",", ":")).encode("utf-8")
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")

    header = encode({"alg": "HS256", "typ": "JWT"})
    payload = encode({"sub": subject, "exp": int(time.time()) + expires_in})
    signing_input = f"{header}.{payload}".encode("ascii")
    signature = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{base64.urlsafe_b64encode(signature).rstrip(b'=').decode('ascii')}"


def request(
    port: int, method: str, path: str, bearer: str | None = None, body: object = None
) -> tuple[int, str, bytes]:
    connection = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        payload = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if payload is not None else {}
        if bearer is not None:
            headers["Authorization"] = "Bearer " + bearer
        connection.request(method, path, body=payload, headers=headers)
        response = connection.getresponse()
        mime = response.getheader("Content-Type", "").split(";", 1)[0]
        return response.status, mime, response.read()
    finally:
        connection.close()


def verify(port: int, secret: str) -> None:
    alice = token(secret, "alice")
    bob = token(secret, "bob")
    status, _, _ = request(port, "GET", "/api/drafts")
    if status != 401:
        raise RuntimeError("Anonymous draft access was not rejected")
    status, _, body = request(port, "GET", "/api/exhibits")
    if status != 200 or not json.loads(body).get("items"):
        raise RuntimeError("Public catalog is not available with identity enabled")
    status, _, health = request(port, "GET", "/actuator/health")
    if status != 200 or json.loads(health).get("status") != "UP":
        raise RuntimeError("Identity health check failed")
    status, _, created_body = request(port, "POST", "/api/drafts", alice, {"title": "合成草稿"})
    if status != 201:
        raise RuntimeError("Authenticated draft creation failed")
    draft = json.loads(created_body)
    if draft.get("owner") != "alice" or not draft.get("id"):
        raise RuntimeError("Draft was not assigned to its subject")
    draft_id = draft["id"]
    status, _, listed = request(port, "GET", "/api/drafts", alice)
    if status != 200 or [item["id"] for item in json.loads(listed)] != [draft_id]:
        raise RuntimeError("Owner cannot list their draft")
    status, _, listed = request(port, "GET", "/api/drafts", bob)
    if status != 200 or json.loads(listed) != []:
        raise RuntimeError("Another subject can list the owner's drafts")
    status, mime, denied = request(port, "GET", f"/api/drafts/{draft_id}", bob)
    if status != 404 or mime != "application/problem+json" or json.loads(denied).get("status") != 404:
        raise RuntimeError("Cross-subject draft read was not denied as ProblemDetail")
    status, _, own = request(port, "GET", f"/api/drafts/{draft_id}", alice)
    if status != 200 or json.loads(own).get("title") != "合成草稿":
        raise RuntimeError("Owner cannot read their draft")
    status, _, _ = request(port, "GET", "/api/drafts", token(secret, "alice", -60))
    if status != 401:
        raise RuntimeError("Expired token was accepted")
    status, mime, invalid = request(port, "POST", "/api/drafts", alice, {"title": ""})
    if status != 400 or mime != "application/problem+json" or json.loads(invalid).get("status") != 400:
        raise RuntimeError("Invalid draft body did not return ProblemDetail")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    with TemporaryDirectory(dir="/tmp" if Path("/tmp").is_dir() else None) as tmp:
        directory = Path(tmp)
        command = java_command(JAR) + ["--spring.profiles.active=identity"]
        result = subprocess.run(command, cwd=directory, env=isolated_env(), timeout=35, text=True, capture_output=True)
        if result.returncode == 0 or "APP_JWT_SECRET" not in result.stdout + result.stderr:
            raise RuntimeError("Missing APP_JWT_SECRET did not produce the expected failure")
        secret = secrets.token_hex(32)
        with running_app(directory, {"APP_JWT_SECRET": secret}) as port:
            verify(port, secret)
    print("Identity authentication, subject isolation and ProblemDetail denials verified.")


if __name__ == "__main__":
    main()
