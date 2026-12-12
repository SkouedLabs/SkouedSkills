#!/usr/bin/env python3
"""Create a new project from the Skeledenn base.

Usage: python create_from_base.py <target-dir> [--name "Display Name"] [--ref <branch|tag|commit>]

Clones the base from GitHub at its default branch, or at --ref when given, removes
the base's own project documents and demo identity providers, renames the base
identifiers and starts a fresh git history with no remote. Prints the base commit
used, to be recorded in the project. Requires git. Standard library only.
The target directory must be missing, empty, or hold only .claude/, docs/ or CLAUDE.md;
files of the base never replace the project documents already there.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BASE_URL = "https://github.com/SkouedLabs/Skeledenn.git"
EXCLUDED = (
    "CLAUDE.md",
    "docker-compose.demo.yml",
    "docs/specification.md",
    "docs/progress.md",
    "docs/screenshots",
)
PRESENT_OK = (".claude", "docs", "CLAUDE.md")
SAFE_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        raise SystemExit("The project name must contain at least one letter or digit.")
    return slug


def replacements(name: str, slug: str) -> list[tuple[str, str]]:
    return [
        ("secure-app-frontend", f"{slug}-frontend"),
        ("secure-app-backend", f"{slug}-backend"),
        ("secure-app-template", slug),
        ("Skeledenn", name),
        ("skeledenn", slug),
    ]


def target_is_usable(target: Path) -> bool:
    if not target.exists():
        return True
    if not target.is_dir():
        return False
    return all(entry.name in PRESENT_OK for entry in target.iterdir())


def run_git(args: list[str], cwd: Path) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, check=False, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed in {cwd}: {result.stderr.strip()}")
    return result.stdout.strip()


def rename_identifiers(root: Path, pairs: list[tuple[str, str]]) -> int:
    changed = 0
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        updated = text
        for old, new in pairs:
            updated = updated.replace(old, new)
        if updated != text:
            path.write_text(updated, encoding="utf-8", newline="\n")
            changed += 1
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a project from the Skeledenn base.")
    parser.add_argument("target", type=Path, help="directory to fill (missing, empty, or holding only .claude, docs or CLAUDE.md)")
    parser.add_argument("--name", help="display name (default: target directory name)")
    parser.add_argument("--ref", help="branch, tag or commit of the base (default: its default branch)")
    args = parser.parse_args(argv)

    if args.ref is not None and not SAFE_REF.fullmatch(args.ref):
        raise SystemExit("--ref must be a branch, tag or commit name without spaces or leading dash.")

    target: Path = args.target.resolve()
    if not target_is_usable(target):
        print(f"Refusing to write into a path with other content: {target}", file=sys.stderr)
        return 1

    name = args.name or target.name
    slug = slugify(name)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        clone = Path(work) / "base"
        run_git(["clone", "--quiet", "--no-checkout", BASE_URL, str(clone)], Path(work))
        run_git(["checkout", "--quiet", args.ref or "origin/HEAD"], clone)
        base_commit = run_git(["rev-parse", "HEAD"], clone)

        for relative in EXCLUDED:
            path = clone / relative
            if path.is_dir():
                shutil.rmtree(path)
            elif path.exists():
                path.unlink()

        target.mkdir(parents=True, exist_ok=True)
        shutil.copytree(clone, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git"))

    changed = rename_identifiers(target, replacements(name, slug))

    git = shutil.which("git")
    if git:
        run_git(["init", "--quiet", "-b", "main"], target)
    else:
        print("git not found; run git init in the target directory.", file=sys.stderr)

    print(f"Created {name} in {target}")
    print(f"Base: {BASE_URL} at commit {base_commit}")
    print(f"Renamed identifiers in {changed} files; removed base project documents and demo providers.")
    print(f"Record the base commit {base_commit} in docs/progress.md (decisions log).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
