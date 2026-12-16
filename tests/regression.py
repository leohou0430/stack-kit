"""Run only against the extracted sample. Mutations never touch the checkout."""

import json
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from smoke import JAR, ROOT, STATIC, java_command, isolated_env


def reject(command, diagnostic):
    with TemporaryDirectory() as cwd:
        result = subprocess.run(command, env=isolated_env(), cwd=cwd, timeout=45, capture_output=True, text=True)
        if not result.returncode or diagnostic not in result.stdout + result.stderr:
            raise AssertionError(f"Expected rejection mentioning {diagnostic}")


def check():
    if not (ROOT.parent.parent / "scripts/public-files.txt").exists():
        raise RuntimeError("Use an extracted Stack Kit archive")
    source = ROOT / "web/src/CatalogPage.vue"
    original = source.read_bytes()
    try:
        source.write_bytes(original.replace("展品目录".encode(), b"catalog-rebuild-proof"))
        subprocess.run(["sh", "./mvnw", "-B", "clean", "verify"], cwd=ROOT, check=True)
        with ZipFile(JAR) as archive:
            if not any(
                b"catalog-rebuild-proof" in archive.read(name)
                for name in archive.namelist()
                if name.startswith(STATIC) and name.endswith(".js")
            ):
                raise AssertionError("Java package contains stale Web assets")
    finally:
        source.write_bytes(original)

    reject(java_command(JAR) + ["--spring.profiles.active=postgresql"], "PostgresqlConfiguration")
    reject(java_command(JAR) + ["--spring.profiles.active=identity"], "IdentityConfiguration")
    spec = ROOT / "api/openapi.json"
    previous = spec.read_bytes()
    try:
        doc = json.loads(previous)
        doc["paths"] = {"/another": {}, **doc["paths"]}
        doc["paths"]["/api/exhibits"]["get"]["parameters"].insert(
            0, {"name": "other", "in": "header", "schema": {"type": "string"}}
        )
        spec.write_text(json.dumps(doc))
        cmd = [sys.executable, str(ROOT / "scripts/smoke.py")]
        subprocess.run(cmd, check=True)
        doc["components"]["schemas"]["Exhibit"]["properties"]["title"]["type"] = "integer"
        spec.write_text(json.dumps(doc))
        reject(cmd, "/items/0/title")
    finally:
        spec.write_bytes(previous)


if __name__ == "__main__":
    check()
