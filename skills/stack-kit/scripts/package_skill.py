"""Check the public file manifest and optionally build a portable distribution ZIP."""

from argparse import ArgumentParser
from pathlib import Path, PurePosixPath
import re
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "scripts/public-files.txt"
EXCLUDED_PARTS = {
    ".DS_Store",
    ".git",
    ".mypy_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "coverage",
    "dist",
    "node_modules",
    "target",
}
MARKDOWN_LINK = re.compile(r"\]\(([^)]+)\)")
Members = dict[Path, bytes]


def read_members() -> Members:
    names = MANIFEST.read_text(encoding="utf-8").splitlines()
    if len(names) != len(set(names)) or "SKILL.md" not in names:
        raise ValueError("Manifest needs SKILL.md and unique entries")
    members = {}
    for name in names:
        relative = PurePosixPath(name)
        if (
            not name
            or relative.is_absolute()
            or ".." in relative.parts
            or relative.as_posix() != name
            or "\\" in name
            or ":" in name
            or EXCLUDED_PARTS.intersection(relative.parts)
            or any(part.startswith(".env") and part != ".env.example" for part in relative.parts)
        ):
            raise ValueError("Invalid relative path in manifest")
        path = ROOT / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Missing or non-portable manifest file: {name}")
        members[path] = path.read_bytes()
    return members


def anchors(blob: bytes) -> set[str]:
    """GitHub-style slugs for ATX headings outside fenced code blocks."""
    seen: set[str] = set()
    fence: str | None = None
    for line in blob.decode("utf-8").splitlines():
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            run = marker.group(1)
            if fence is None:
                fence = run
            elif run[0] == fence[0] and len(run) >= len(fence):
                fence = None
            continue
        if fence is not None:
            continue
        heading = re.match(r"^#{1,6} +(.+)$", line)
        if not heading:
            continue
        base = re.sub(r"[^\w -]", "", heading.group(1).strip().lower()).replace(" ", "-")
        slug = base
        index = 0
        while slug in seen:
            index += 1
            slug = f"{base}-{index}"
        seen.add(slug)
    return seen


def check_links(members: Members) -> None:
    for path, blob in members.items():
        text = blob.decode("utf-8")
        if path.suffix != ".md":
            continue
        for target in MARKDOWN_LINK.findall(text):
            url = urlsplit(target)
            if url.scheme in ("http", "https"):
                continue
            if url.scheme or url.netloc or url.path.startswith("/"):
                raise ValueError(f"Non-portable reference in {path.relative_to(ROOT)}")
            linked = (path.parent / unquote(url.path)).resolve() if url.path else path
            if linked not in members:
                raise ValueError(f"Unpackaged reference in {path.relative_to(ROOT)}: {target}")

            if url.fragment and unquote(url.fragment) not in anchors(members[linked]):
                raise ValueError(f"Unknown section in {path.relative_to(ROOT)}: {target}")


PRIVACY = (
    ("local path", re.compile(r"/(?:Users|home)/[^\s\"'`)>]+|/private/var/folders/\S+|[A-Za-z]:\\Users\\\S+")),
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    (
        "access token",
        re.compile(
            r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
            r"|AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9_-]{20,})\b"
        ),
    ),
)


def check_privacy(members: Members) -> None:
    """Reject content that would tie the distribution to a person, machine or credential."""
    for path, blob in members.items():
        if path == Path(__file__).resolve():
            continue
        text = blob.decode("utf-8", errors="replace")
        for label, pattern in PRIVACY:
            match = pattern.search(text)
            if match:
                line = text.count("\n", 0, match.start()) + 1
                raise ValueError(f"Privacy pattern ({label}) in {path.relative_to(ROOT)}:{line}")


def write_archive(output: Path, members: Members) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temporary:
        staging = Path(temporary) / "distribution.zip"
        with ZipFile(staging, "w") as archive:
            for path, blob in sorted(members.items()):
                name = (PurePosixPath("stack-kit") / path.relative_to(ROOT).as_posix()).as_posix()
                entry = ZipInfo(name)
                entry.compress_type = ZIP_DEFLATED
                entry.create_system = 3
                entry.external_attr = (0o100755 if path.name == "mvnw" else 0o100644) << 16
                archive.writestr(entry, blob)
        staging.replace(output)


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", help="ZIP output path")
    options = parser.parse_args()
    members = read_members()
    check_links(members)
    check_privacy(members)
    if options.output:
        if options.output.suffix.lower() != ".zip":
            parser.error("Output must be a .zip file")
        write_archive(options.output, members)
    print(f"Validated {len(members)} public skill files.")


if __name__ == "__main__":
    main()
