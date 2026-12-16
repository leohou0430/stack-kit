"""Summarize the exact archive, sample runtime and locked Web dependency set."""

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any
from zipfile import ZipFile


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def inventory(archive: Path) -> dict[str, Any]:
    with ZipFile(archive) as package:
        lock = json.loads(package.read("stack-kit/assets/java-vue/web/package-lock.json"))
        files = {name: digest(package.read(name)) for name in package.namelist()}
    dependencies = {}
    for name, item in lock["packages"].items():
        if not name:
            continue
        if not item.get("integrity") or not item.get("license"):
            raise ValueError(f"Missing integrity or license for {name}")
        dependencies[name] = {key: item[key] for key in ("version", "license", "integrity")}
    jar = archive.parent / "stack-kit/assets/java-vue/target/exhibit-catalog.jar"
    with ZipFile(jar) as application:
        runtime = {
            name: digest(application.read(name))
            for name in application.namelist()
            if name.startswith(("BOOT-INF/lib/", "BOOT-INF/classes/static/")) and not name.endswith("/")
        }
    if not any(path.endswith(".js") for path in runtime) or not any(path.endswith(".jar") for path in runtime):
        raise ValueError("Incomplete application")
    return {
        "archiveSha256": digest(archive.read_bytes()),
        "files": files,
        "sampleJarSha256": digest(jar.read_bytes()),
        "sampleRuntime": runtime,
        "webLockIncludingDev": dependencies,
    }


def differences(baseline: dict[str, Any], current: dict[str, Any]) -> dict[str, dict[str, list[str]]]:
    result: dict[str, dict[str, list[str]]] = {}
    for field in ("files", "sampleRuntime", "webLockIncludingDev"):
        old = baseline.get(field, {})
        new = current.get(field, {})
        result[field] = {
            "added": sorted(set(new) - set(old)),
            "removed": sorted(set(old) - set(new)),
            "changed": sorted(name for name in set(old) & set(new) if old[name] != new[name]),
        }
    result["summary"] = {
        "archiveChanged": [],
        "jarChanged": [],
    }
    if baseline.get("archiveSha256") != current.get("archiveSha256"):
        result["summary"]["archiveChanged"].append("archiveSha256")
    if baseline.get("sampleJarSha256") != current.get("sampleJarSha256"):
        result["summary"]["jarChanged"].append("sampleJarSha256")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--baseline", type=Path, help="print a diff against an earlier inventory.json")
    arguments = parser.parse_args()
    current = inventory(arguments.archive)
    if arguments.baseline:
        baseline = json.loads(arguments.baseline.read_text(encoding="utf-8"))
        print(json.dumps(differences(baseline, current), indent=2, sort_keys=True))
    else:
        print(json.dumps(current, indent=2, sort_keys=True))
