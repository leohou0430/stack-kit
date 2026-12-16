"""Verify the public catalog using its packaged Java application."""

import argparse
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
JAR = ROOT / "target/exhibit-catalog.jar"
STATIC = "BOOT-INF/classes/static/"
PORT_PATTERN = re.compile(r"Tomcat started on port (\d+)")
SCRIPT_URL = re.compile(r'<script\b[^>]*\bsrc="(/assets/[^"]+)"')


def wait_for_port(process: subprocess.Popen[bytes], output: Path) -> int:
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline and process.poll() is None:
        match = PORT_PATTERN.search(output.read_text(encoding="utf-8", errors="replace"))
        if match:
            return int(match.group(1))
        time.sleep(0.15)
    raise RuntimeError("Packaged application did not report a listening port")


def get(port: int, path: str) -> tuple[str, bytes]:
    connection = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        require(response.status == 200, f"Unexpected HTTP status {response.status} for {path}")
        mime = response.getheader("Content-Type", "").split(";", 1)[0]
        return mime, response.read()
    finally:
        connection.close()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def check_http(port: int, index: bytes, script_path: str, script: bytes) -> None:
    mime, actual = get(port, "/")
    require(mime == "text/html" and actual == index, "Served HTML differs from the JAR resource")
    _, actual = get(port, script_path)
    require(actual == script, "Served Web bundle differs from the JAR resource")
    mime, health = get(port, "/actuator/health")
    require(mime in ("application/json", "application/vnd.spring-boot.actuator.v3+json"), "Unexpected health type")
    require(json.loads(health).get("status") == "UP", "Application health is not UP")

    run_web("contract", port)


def run_web(name: str, port: int) -> None:
    subprocess.run(
        ["node", str(ROOT / "web" / (name + ".ts")), f"http://127.0.0.1:{port}"],
        check=True,
        timeout=90,
    )


def java_command(jar: Path) -> list[str]:
    home = os.environ.get("JAVA_HOME")
    java = str(Path(home) / "bin" / "java") if home else "java"
    return [java, "-jar", str(jar), "--server.address=127.0.0.1", "--server.port=0"]


def isolated_env() -> dict[str, str]:
    return {key: os.environ[key] for key in ("PATH", "JAVA_HOME", "SystemRoot", "WINDIR") if key in os.environ}


def check_metadata(archive: ZipFile) -> None:
    names = archive.namelist()
    require(
        not any(name.startswith("BOOT-INF/lib/lombok-") for name in names), "Lombok is present in the runtime artifact"
    )
    require("META-INF/build-info.properties" in names, "Missing build metadata in the runtime artifact")
    require(
        b"build.version=1.0.0-SNAPSHOT" in archive.read("META-INF/build-info.properties"), "Unexpected build version"
    )
    require("META-INF/sbom/application.cdx.json" in names, "Missing SBOM in the runtime artifact")
    sbom = json.loads(archive.read("META-INF/sbom/application.cdx.json"))
    require(sbom.get("bomFormat") == "CycloneDX" and sbom.get("components"), "Invalid CycloneDX SBOM")
    for name in names:
        if name.endswith("/git.properties"):
            properties = archive.read(name).decode("utf-8")
            require(
                "git.build.user" not in properties and "git.build.host" not in properties,
                "Git properties expose build machine details",
            )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", action="store_true")
    options = parser.parse_args()
    with ZipFile(JAR) as archive:
        check_metadata(archive)
        index = archive.read(STATIC + "index.html")
        match = SCRIPT_URL.search(index.decode("utf-8"))
        if match is None:
            raise RuntimeError("Built HTML does not reference a Web asset")
        script_path = match.group(1)
        script = archive.read(STATIC + script_path.lstrip("/"))

    with tempfile.TemporaryDirectory(prefix="catalog-smoke-") as temporary:
        output = Path(temporary) / "app.log"
        with output.open("w", encoding="utf-8") as log:
            process = subprocess.Popen(
                java_command(JAR),
                cwd=temporary,
                env=isolated_env(),
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            try:
                port = wait_for_port(process, output)
                check_http(port, index, script_path, script)
                if options.browser:
                    run_web("browser", port)
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()

    print("Packaged HTML, Web bundle, metadata and catalog HTTP contract verified.")


if __name__ == "__main__":
    main()
