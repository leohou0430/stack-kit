"""Verify the public catalog using its packaged Java application."""

from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from urllib.parse import urlencode
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
JAR = ROOT / "target/exhibit-catalog.jar"
STATIC = "BOOT-INF/classes/static/"
PORT_PATTERN = re.compile(r"Tomcat started on port (\d+)")
SCRIPT_URL = re.compile(r'<script\b[^>]*\bsrc="(/assets/[^"]+)"')


def wait_for_port(process, output):
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline and process.poll() is None:
        match = PORT_PATTERN.search(output.read_text(encoding="utf-8", errors="replace"))
        if match:
            return int(match.group(1))
        time.sleep(0.15)
    raise RuntimeError("Packaged application did not report a listening port")


def get(port, path):
    connection = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        require(response.status == 200, f"Unexpected HTTP status {response.status} for {path}")
        mime = response.getheader("Content-Type", "").split(";", 1)[0]
        return mime, response.read()
    finally:
        connection.close()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_http(port, index, script_path, script):
    mime, actual = get(port, "/")
    require(mime == "text/html" and actual == index, "Served HTML differs from the JAR resource")
    _, actual = get(port, script_path)
    require(actual == script, "Served Web bundle differs from the JAR resource")

    spec = json.loads((ROOT / "api/openapi.json").read_text(encoding="utf-8"))
    path = next(iter(spec["paths"]))
    operation = spec["paths"][path]["get"]
    query_parameter = operation["parameters"][0]["name"]
    required_fields = set(spec["components"]["schemas"]["Exhibit"]["required"])
    for query, expected_ids in (("", ["blue-cube", "paper-moon"]), ("蓝色", ["blue-cube"]), ("无匹配", [])):
        mime, body = get(port, path + "?" + urlencode({query_parameter: query}))
        require(mime == "application/json", "Catalog response media type does not match")
        items = json.loads(body)["items"]
        require(isinstance(items, list), "Catalog items must be an array")
        require(all(required_fields <= item.keys() for item in items), "Catalog schema is incomplete")
        require(all(isinstance(item[key], str) for item in items for key in required_fields),
                "Catalog fields must be strings")
        require([item["id"] for item in items] == expected_ids, "Unexpected catalog search result")


def main():
    with ZipFile(JAR) as archive:
        require(not any(name.startswith("BOOT-INF/lib/lombok-") for name in archive.namelist()),
                "Lombok is present in the runtime artifact")
        index = archive.read(STATIC + "index.html")
        match = SCRIPT_URL.search(index.decode("utf-8"))
        require(match is not None, "Built HTML does not reference a Web asset")
        script_path = match.group(1)
        script = archive.read(STATIC + script_path.lstrip("/"))

    with tempfile.TemporaryDirectory(prefix="catalog-smoke-") as temporary:
        output = Path(temporary) / "app.log"
        java_home = os.environ.get("JAVA_HOME")
        java = str(Path(java_home) / "bin" / "java") if java_home else "java"
        environment = {
            key: os.environ[key]
            for key in ("PATH", "SystemRoot", "WINDIR")
            if key in os.environ
        }
        with output.open("w", encoding="utf-8") as log:
            process = subprocess.Popen(
                [java, "-jar", str(JAR), "--server.address=127.0.0.1", "--server.port=0"],
                cwd=temporary,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            try:
                port = wait_for_port(process, output)
                check_http(port, index, script_path, script)
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()

    print("Packaged HTML, Web bundle and catalog HTTP contract verified.")


if __name__ == "__main__":
    main()
