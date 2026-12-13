#!/usr/bin/env python3
"""Inventory every external source a project pulls from at build time.

Scans Dockerfiles, compose files, CI files, scripts and lockfiles for base images,
OS packages, language packages, downloads and TLS bypass flags. Read-only.

    python inventory.py <project-dir> [--json] [--profile enterprise.env --check]

With --check, entries whose host is not provided by the enterprise profile are
violations and the exit code is 1.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".mypy_cache",
             ".ruff_cache", "reports"}
LOCKFILES = {"package-lock.json", "uv.lock", "poetry.lock", "pnpm-lock.yaml", "yarn.lock", "Pipfile.lock"}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1", "example.com", "example.org", "example.net"}

URL_RE = re.compile(r"https?://([A-Za-z0-9._-]+)(?::\d+)?[^\s\"'\\)>]*")
VAR_RE = re.compile(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)")

RUN_RULES = [
    ("os-package", "apt", re.compile(r"\bapt(?:-get)?\s+(?:-\S+\s+)*(?:install|update|upgrade)\b")),
    ("os-package", "apk", re.compile(r"\bapk\s+(?:-\S+\s+)*(?:add|update|upgrade)\b")),
    ("os-package", "dnf", re.compile(r"\b(?:dnf|yum|microdnf)\s+(?:-\S+\s+)*(?:install|update|upgrade|module|config-manager)\b")),
    ("language-package", "pip", re.compile(r"\b(?:pip3?|uv\s+pip|uv\s+sync|uv\s+add|poetry\s+install)\b")),
    ("language-package", "npm", re.compile(r"\b(?:npm|pnpm|yarn)\s+(?:ci|install|i|add)\b")),
    ("language-package", "go", re.compile(r"\bgo\s+(?:mod\s+download|install|get)\b")),
    ("language-package", "maven", re.compile(r"\b(?:mvn|gradle)\b")),
    ("language-package", "cargo", re.compile(r"\bcargo\s+(?:install|build|fetch)\b")),
    ("language-package", "gem", re.compile(r"\b(?:gem\s+install|bundle\s+install)\b")),
    ("download", "curl", re.compile(r"\bcurl\b")),
    ("download", "wget", re.compile(r"\bwget\b")),
    ("download", "git", re.compile(r"\bgit\s+clone\b")),
]

TLS_BYPASS = [
    re.compile(p) for p in (
        r"--trusted-host", r"strict-ssl\s*=\s*false", r"NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*0",
        r"\bverify\s*=\s*False", r"rejectUnauthorized\s*:\s*false", r"--no-check-certificate",
        r"\bcurl\b[^\n|;&]*\s(?:-k|--insecure)\b", r"sslverify\s*=\s*0", r"gpgcheck\s*=\s*0",
        r"--allow-untrusted", r"--nogpgcheck", r"GIT_SSL_NO_VERIFY", r"-o\s+Acquire::https::Verify-Peer=false",
        r"insecure-skip-tls-verify", r"PYTHONHTTPSVERIFY\s*=\s*0",
    )
]


def registry_of(ref: str) -> str:
    """Return the registry host of an image reference (docker.io when implicit)."""
    ref = ref.split("@", 1)[0]
    first = ref.split("/", 1)[0]
    if "/" in ref and ("." in first or ":" in first or first == "localhost"):
        return first.split(":", 1)[0] if first.count(":") == 1 and first.split(":")[1].isdigit() else first
    return "docker.io"


def logical_lines(text: str):
    """Yield (first_line_number, joined_text) joining backslash continuations."""
    buf, start = [], 0
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not buf:
            start = number
        if line.endswith("\\"):
            buf.append(line[:-1])
            continue
        buf.append(line)
        yield start, " ".join(part.strip() for part in buf)
        buf = []
    if buf:
        yield start, " ".join(part.strip() for part in buf)


def kind_of(path: Path) -> str | None:
    name = path.name
    base = name[:-5] if name.endswith(".tmpl") else name
    if base == "Dockerfile" or base.startswith("Dockerfile.") or base.endswith(".Dockerfile"):
        return "dockerfile"
    if re.fullmatch(r"(docker-)?compose[\w.-]*\.ya?ml", base):
        return "compose"
    if base in LOCKFILES:
        return "lockfile"
    if base in {".npmrc", "pip.conf", "pip.ini", ".yarnrc", ".yarnrc.yml", "settings.xml", "nuget.config"} or \
       re.fullmatch(r"requirements[\w.-]*\.txt", base):
        return "pkgconfig"
    if base == ".gitlab-ci.yml" or ".github/workflows" in path.as_posix() or base.endswith((".sh", "Makefile")) or base == "Makefile":
        return "script"
    if base == "pyproject.toml":
        return "pkgconfig"
    return None


def scan(root: Path) -> tuple[list[dict], dict[str, Counter]]:
    entries: list[dict] = []
    lock_hosts: dict[str, Counter] = {}

    def add(category, tool, path, line, host, detail):
        entries.append({"category": category, "tool": tool, "file": path.relative_to(root).as_posix(),
                        "line": line, "host": host, "detail": detail[:200]})

    for path in sorted(root.rglob("*")):
        if not path.is_file() or any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        kind = kind_of(path)
        if not kind:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        if kind == "lockfile":
            lock_hosts[path.relative_to(root).as_posix()] = Counter(m.group(1) for m in URL_RE.finditer(text))
            continue

        stages: set[str] = set()
        for number, line in logical_lines(text):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            for pattern in TLS_BYPASS:
                if pattern.search(stripped):
                    add("tls-bypass", "-", path, number, "-", stripped)
                    break

            if kind == "dockerfile":
                upper = stripped.upper()
                if upper.startswith("FROM "):
                    parts = stripped.split()
                    args = [p for p in parts[1:] if not p.startswith("--")]
                    ref = args[0]
                    if len(args) >= 3 and args[1].upper() == "AS":
                        stages.add(args[2])
                    if ref in stages or ref == "scratch":
                        continue
                    var = VAR_RE.search(ref)
                    add("base-image", "FROM", path, number, f"${{{var.group(1)}}}" if var else registry_of(ref), ref)
                    continue
                if upper.startswith(("COPY ", "ADD ")) and "--from=" in stripped.lower():
                    continue
                if upper.startswith(("RUN ", "ADD ", "ENV ", "ARG ")):
                    classified = False
                    for category, tool, rule in RUN_RULES:
                        if rule.search(stripped):
                            hosts = [m.group(1) for m in URL_RE.finditer(stripped)] or ["(package index)"]
                            for host in hosts:
                                add(category, tool, path, number, host, stripped)
                            classified = True
                            break
                    if not classified:
                        for m in URL_RE.finditer(stripped):
                            add("url", "-", path, number, m.group(1), stripped)
            elif kind == "compose":
                m = re.match(r"image:\s*['\"]?([^\s'\"#]+)", stripped)
                if m:
                    ref = m.group(1)
                    var = VAR_RE.search(ref)
                    add("base-image", "image", path, number, f"${{{var.group(1)}}}" if var else registry_of(ref), ref)
                for m in URL_RE.finditer(stripped):
                    add("url", "-", path, number, m.group(1), stripped)
            else:
                for m in URL_RE.finditer(stripped):
                    add("url", "-", path, number, m.group(1), stripped)
                if kind == "pkgconfig" and re.search(r"(index-url|registry|extra-index-url)", stripped):
                    add("language-package", "config", path, number, "(package index)", stripped)
    return entries, lock_hosts


def load_profile(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip().strip("'\"")
    return values


MIRROR_KEYS = {"apt": "APT_MIRROR", "apk": "APK_MIRROR", "dnf": "DNF_BASEURL", "pip": "PIP_INDEX_URL",
               "npm": "NPM_REGISTRY", "go": "GO_PROXY", "maven": "MAVEN_MIRROR"}


WIRED_NAMES = {"pip": ("PIP_INDEX_URL", "UV_DEFAULT_INDEX"), "npm": ("NPM_CONFIG_REGISTRY",), "go": ("GOPROXY",)}


def allowed_hosts(profile: dict[str, str]) -> set[str]:
    """Hosts the profile provides. The public Docker Hub is never implied: list it in ALLOWED_HOSTS to accept it."""
    hosts = set(LOCAL_HOSTS)
    for key, value in profile.items():
        if not value:
            continue
        if key == "ALLOWED_HOSTS":
            hosts.update(h.strip() for h in value.split(",") if h.strip())
            continue
        for m in URL_RE.finditer(value):
            hosts.add(m.group(1))
        if (key.endswith("_IMAGE") or key == "IMAGE_REGISTRY") and registry_of(value) != "docker.io":
            hosts.add(registry_of(value))
    return hosts


def overridden(root: Path) -> tuple[set[str], set[str]]:
    """Return (forked original Dockerfiles, compose image refs) that docker-compose.enterprise.yml replaces."""
    overlay = root / "docker-compose.enterprise.yml"
    if not overlay.is_file():
        return set(), set()
    text = overlay.read_text(encoding="utf-8")
    forks = {Path(m.group(1)).name for m in re.finditer(r"dockerfile:\s*(\S+)", text)}
    images = {m.group(1) for m in re.finditer(r"image:\s*\$\{[A-Za-z0-9_]+:-([^}]+)\}", text)}
    originals = set()
    for path in root.rglob("Dockerfile*"):
        parts = path.relative_to(root).parts
        folder = "-".join(parts[:-1]) or "root"
        name = f"{folder}.Dockerfile" if parts[-1] == "Dockerfile" else f"{folder}-{parts[-1]}"
        if name in forks and "enterprise" not in parts:
            originals.add(path.relative_to(root).as_posix())
    return originals, images


def violations(entries, lock_hosts, profile, root: Path) -> list[str]:
    allowed = allowed_hosts(profile)
    forked, replaced_images = overridden(root)
    found = []
    for e in entries:
        host = e["host"]
        if e["category"] == "url" and (re.match(r"ARG\s+(?:PIP_INDEX_URL|UV_DEFAULT_INDEX|NPM_CONFIG_REGISTRY|GOPROXY)=", e["detail"])
                                       or re.search(r"\$\{\w+:-https?://", e["detail"])):
            continue
        if e["file"] in forked or (e["file"].startswith("docker-compose") and e["detail"] in replaced_images):
            continue
        if e["category"] == "tls-bypass":
            found.append(f"{e['file']}:{e['line']} TLS verification disabled: {e['detail']}")
        elif host.startswith("${"):
            if host[2:-1] not in profile:
                found.append(f"{e['file']}:{e['line']} variable {host} is not defined in the profile")
        elif host == "(package index)":
            if e["tool"] == "config":
                continue
            key = MIRROR_KEYS.get(e["tool"], f"{e['tool'].upper()}_MIRROR")
            source = (root / e["file"]).read_text(encoding="utf-8", errors="replace")
            if not profile.get(key):
                found.append(f"{e['file']}:{e['line']} {e['tool']} uses its default index and the profile sets no {key}")
            elif not any(name in source for name in (key, *WIRED_NAMES.get(e['tool'], ()))):
                found.append(f"{e['file']}:{e['line']} {e['tool']} never reads {key}: the mirror is not wired in this file")
        elif host not in allowed:
            found.append(f"{e['file']}:{e['line']} public host {host}: {e['detail']}")
    for name, counter in lock_hosts.items():
        for host, count in counter.items():
            if host not in allowed:
                found.append(f"{name}: {count} URLs on public host {host} (rewrite the lockfile from the mirror)")
    return found


def render_markdown(entries, lock_hosts) -> str:
    out = ["# External sources", ""]
    for category in ("base-image", "os-package", "language-package", "download", "url", "tls-bypass"):
        rows = [e for e in entries if e["category"] == category]
        if not rows:
            continue
        out += [f"## {category}", "", "| File | Line | Tool | Host | Detail |", "|---|---|---|---|---|"]
        for e in rows:
            detail = e["detail"].replace("|", "\\|")
            out.append(f"| {e['file']} | {e['line']} | {e['tool']} | {e['host']} | `{detail}` |")
        out.append("")
    if lock_hosts:
        out += ["## lockfiles", "", "| File | Host | URLs |", "|---|---|---|"]
        for name, counter in lock_hosts.items():
            for host, count in counter.most_common():
                out.append(f"| {name} | {host} | {count} |")
        out.append("")
    if not entries and not lock_hosts:
        out.append("No external source found.")
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project", type=Path)
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    parser.add_argument("--profile", type=Path, help="enterprise.env profile")
    parser.add_argument("--check", action="store_true", help="exit 1 when a source is not covered by the profile")
    args = parser.parse_args()

    root = args.project.resolve()
    if not root.is_dir():
        print(f"Not a directory: {root}", file=sys.stderr)
        return 2
    entries, lock_hosts = scan(root)

    if args.check:
        if not args.profile:
            print("--check needs --profile", file=sys.stderr)
            return 2
        found = violations(entries, lock_hosts, load_profile(args.profile), root)
        for item in found:
            print(item)
        print(f"{len(found)} violation(s)")
        return 1 if found else 0

    if args.json:
        print(json.dumps({"entries": entries, "lockfiles": {k: dict(v) for k, v in lock_hosts.items()}}, indent=2))
    else:
        print(render_markdown(entries, lock_hosts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
