#!/usr/bin/env python3
"""Create a new project skeleton from templates/new-project.

Usage: python new_project.py <target-dir> [--name "Display Name"]

Standard library only. The target directory must be missing, empty, or hold only
.claude/, docs/ or CLAUDE.md; files that already exist are kept.
"""

from __future__ import annotations

import argparse
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent / "templates" / "new-project"
TEMPLATE_SUFFIX = ".tmpl"
PRESENT_OK = (".claude", "docs", "CLAUDE.md")
POSTGRES_PASSWORD_LINE = re.compile(r"^POSTGRES_PASSWORD=.*$", re.MULTILINE)


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        raise SystemExit("The project name must contain at least one letter or digit.")
    return slug


def render(text: str, name: str, slug: str) -> str:
    return text.replace("{{PROJECT_NAME}}", name).replace("{{PROJECT_SLUG}}", slug)


def destination_for(source: Path) -> Path:
    relative = source.relative_to(TEMPLATE_ROOT).as_posix()
    if relative.endswith(TEMPLATE_SUFFIX):
        relative = relative[: -len(TEMPLATE_SUFFIX)]
    return Path(relative)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a new project skeleton.")
    parser.add_argument("target", type=Path, help="directory to fill (missing, empty, or holding only .claude, docs or CLAUDE.md)")
    parser.add_argument("--name", help="display name (default: target directory name)")
    args = parser.parse_args(argv)

    target: Path = args.target.resolve()
    if target.exists() and not target.is_dir():
        print(f"Refusing to write into a path that is not a directory: {target}", file=sys.stderr)
        return 1
    if target.is_dir() and any(entry.name not in PRESENT_OK for entry in target.iterdir()):
        print(f"Refusing to write into a path with other content: {target}", file=sys.stderr)
        return 1

    name = args.name or target.name
    slug = slugify(name)
    target.mkdir(parents=True, exist_ok=True)

    for source in sorted(p for p in TEMPLATE_ROOT.rglob("*") if p.is_file()):
        destination = target / destination_for(source)
        if destination.exists():
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        content = render(source.read_text(encoding="utf-8"), name, slug)
        destination.write_text(content, encoding="utf-8", newline="\n")

    example = (target / ".env.example").read_text(encoding="utf-8")
    password = secrets.token_urlsafe(32)
    env_content = POSTGRES_PASSWORD_LINE.sub(f"POSTGRES_PASSWORD={password}", example)
    (target / ".env").write_text(env_content, encoding="utf-8", newline="\n")

    git = shutil.which("git")
    if git:
        result = subprocess.run([git, "init", "-q", "-b", "main"], cwd=target, check=False)
        if result.returncode != 0:
            print("git init failed; run it manually in the target directory.", file=sys.stderr)

    print(f"Created {name} in {target}")
    print("Next: set BOOTSTRAP_ADMIN_PASSWORD in .env, then run: docker compose up -d")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
