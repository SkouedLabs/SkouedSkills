#!/usr/bin/env python3
"""Make the base images of a project replaceable without changing its behaviour.

Every external `FROM <image>` of a Dockerfile becomes `FROM ${NAME}` with a global
`ARG NAME=<image>` default, so a build without a profile is identical to the original.
Compose services that use `image:` get the same treatment. Stages that run pip, uv, npm or go
also declare the environment variable the tool reads for its index (`PIP_INDEX_URL`,
`NPM_CONFIG_REGISTRY`, `GOPROXY`), defaulting to the public index. OS package managers
(apk, apt, dnf) and certificates need a manual step (reference/ecosystems.md). The profile values are
supplied through `docker-compose.enterprise.yml` and `enterprise.env`.

    python parametrize.py <project-dir> [--mode inplace|fork] [--write]

Modes:
  inplace  edit the Dockerfiles (small diff, for an internal fork)
  fork     leave the Dockerfiles untouched; write parametrized copies under
           deploy/enterprise/ and point the overlay at them (for a project that
           keeps tracking its upstream)

Without --write the changes are printed as a diff and nothing is touched.
Requires `docker compose` (or `podman compose`) to read the compose file.
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build"}
FROM_RE = re.compile(r"^(?P<lead>\s*FROM\s+(?:--\S+\s+)*)(?P<ref>\S+)(?P<rest>(?:\s+AS\s+\S+)?\s*)$", re.IGNORECASE)
REFERENCE_DIR = Path(__file__).resolve().parent.parent / "reference"
COMPOSE_NAMES = ("compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml")
OVERLAY = "docker-compose.enterprise.yml"
TOOLS = (
    ("pip", re.compile(r"\bpip3?\s+install\b")),
    ("uv", re.compile(r"\buv\s+(?:pip|sync|add)\b")),
    ("npm", re.compile(r"\b(?:npm|pnpm|yarn)\s+(?:ci|install|i|add)\b")),
    ("go", re.compile(r"\bgo\s+(?:mod\s+download|install|get)\b")),
)
WIRING = {
    "pip": ("PIP_INDEX_URL", "PIP_INDEX_URL", "https://pypi.org/simple"),
    "uv": ("UV_DEFAULT_INDEX", "PIP_INDEX_URL", "https://pypi.org/simple"),
    "npm": ("NPM_CONFIG_REGISTRY", "NPM_REGISTRY", "https://registry.npmjs.org/"),
    "go": ("GOPROXY", "GO_PROXY", "https://proxy.golang.org,direct"),
}
GITIGNORE_LINES = ["enterprise.env", "deploy/enterprise/secrets/", "deploy/enterprise/ca/"]


def find_dockerfiles(root: Path) -> list[Path]:
    found = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or any(p in SKIP_DIRS for p in path.relative_to(root).parts):
            continue
        name = path.name
        if name == "Dockerfile" or name.startswith("Dockerfile.") or name.endswith(".Dockerfile"):
            if "deploy/enterprise" not in path.relative_to(root).as_posix():
                found.append(path)
    return found


class Names:
    """Stable variable names: one per distinct image reference."""

    def __init__(self) -> None:
        self.by_ref: dict[str, str] = {}

    def of(self, ref: str) -> str:
        if ref in self.by_ref:
            return self.by_ref[ref]
        repo = ref.split("@", 1)[0].rsplit(":", 1)[0] if ":" in ref.split("/")[-1] else ref.split("@", 1)[0]
        base = re.sub(r"[^A-Za-z0-9]+", "_", repo.rsplit("/", 1)[-1]).strip("_").upper() + "_IMAGE"
        name, n = base, 2
        while name in self.by_ref.values():
            name, n = f"{base}_{n}", n + 1
        self.by_ref[ref] = name
        return name


def rewrite(text: str, names: Names) -> tuple[str, dict[str, str], dict[str, tuple[str, str]]]:
    """Return the parametrized text, the {VAR: image ref} and the {ARG: (profile key, default)} it declares."""
    lines = text.splitlines()
    stages: set[str] = set()
    images: dict[str, str] = {}
    wired: dict[str, tuple[str, str]] = {}
    stage_tools: dict[int, list[str]] = {}
    first_from = None
    current = None
    existing_args = set(re.findall(r"^\s*ARG\s+(\w+)", text, re.MULTILINE))
    for index, line in enumerate(lines):
        m = FROM_RE.match(line)
        if m:
            current = index
            if first_from is None:
                first_from = index
            ref = m.group("ref")
            alias = re.search(r"\bAS\s+(\S+)", m.group("rest"), re.IGNORECASE)
            if not (ref in stages or ref.lower() == "scratch" or "$" in ref):
                var = names.of(ref)
                images[var] = ref
                lines[index] = f"{m.group('lead')}${{{var}}}{m.group('rest')}"
            if alias:
                stages.add(alias.group(1))
            continue
        if current is None or line.lstrip().startswith("#"):
            continue
        for tool, rule in TOOLS:
            if rule.search(line) and tool not in stage_tools.setdefault(current, []):
                stage_tools[current].append(tool)

    inserts: list[tuple[int, list[str]]] = []
    for index, tools in stage_tools.items():
        declared = []
        for tool in tools:
            arg, key, default = WIRING[tool]
            if arg in existing_args:
                continue
            declared.append(f"ARG {arg}={default}")
            wired[arg] = (key, default)
        if declared:
            inserts.append((index + 1, declared))
    if images:
        inserts.append((first_from or 0, [f"ARG {var}={ref}" for var, ref in images.items()] + [""]))
    if not images and not wired:
        return text, {}, {}
    for position, block in sorted(inserts, key=lambda item: item[0], reverse=True):
        lines[position:position] = block
    return "\n".join(lines) + ("\n" if text.endswith("\n") else ""), images, wired


def compose_config(root: Path, engine: str) -> dict:
    files = [n for n in COMPOSE_NAMES if (root / n).is_file()]
    if not files:
        raise SystemExit("No compose file found in the project root")
    cmd = [engine, "compose", "-f", files[0], "config", "--no-interpolate", "--no-path-resolution", "--format", "json"]
    result = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"{' '.join(cmd)} failed:\n{result.stderr.strip()}")
    return json.loads(result.stdout)


def build_overlay(root, config, dockerfiles, names, mode):
    """Return overlay YAML text and the {VAR: ref} defaults it relies on."""
    by_path = {p.resolve(): p for p in dockerfiles}
    services: dict[str, dict] = {}
    defaults: dict[str, str] = {}
    for name, svc in (config.get("services") or {}).items():
        build = svc.get("build")
        if build:
            build = {"context": build} if isinstance(build, str) else build
            context = (root / build.get("context", ".")).resolve()
            dockerfile = (context / build.get("dockerfile", "Dockerfile")).resolve()
            source = by_path.get(dockerfile)
            if not source:
                continue
            _, used, wired = rewrite(source.read_text(encoding="utf-8"), Names_clone(names))
            if not used and not wired:
                continue
            args = {var: f"${{{var}:-{ref}}}" for var, ref in used.items()}
            args.update({arg: f"${{{key}:-{default}}}" for arg, (key, default) in wired.items()})
            entry: dict = {"args": args}
            defaults.update(used)
            if mode == "fork":
                entry["dockerfile"] = os.path.relpath(fork_path(root, source), context).replace("\\", "/")
            services[name] = {"build": entry}
        elif svc.get("image") and "$" not in svc["image"]:
            var = names.of(svc["image"])
            defaults[var] = svc["image"]
            services[name] = {"image": f"${{{var}:-{svc['image']}}}"}
    lines = ["services:"]
    for name, body in services.items():
        lines.append(f"  {name}:")
        if "image" in body:
            lines.append(f"    image: {body['image']}")
        else:
            lines.append("    build:")
            if "dockerfile" in body["build"]:
                lines.append(f"      dockerfile: {body['build']['dockerfile']}")
            lines.append("      args:")
            for var, value in body["build"]["args"].items():
                lines.append(f"        {var}: {value}")
    return "\n".join(lines) + "\n", defaults


def Names_clone(names: Names) -> Names:
    clone = Names()
    clone.by_ref = dict(names.by_ref)
    return clone


def fork_path(root: Path, source: Path) -> Path:
    parts = source.relative_to(root).parts
    folder = "-".join(parts[:-1]) or "root"
    name = f"{folder}.Dockerfile" if parts[-1] == "Dockerfile" else f"{folder}-{parts[-1]}"
    return root / "deploy" / "enterprise" / name


def profile_example(defaults: dict[str, str]) -> str:
    template = (REFERENCE_DIR / "enterprise.env.example").read_text(encoding="utf-8")
    block = "\n".join(f"{var}={ref}" for var, ref in sorted(defaults.items()))
    return template.replace("# @IMAGES@", block)


def append_unique(path: Path, lines: list[str], header: str) -> bool:
    existing = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    missing = [line for line in lines if line not in existing]
    if not missing:
        return False
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        if existing and existing[-1] != "":
            handle.write("\n")
        handle.write(f"{header}\n" + "\n".join(missing) + "\n")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project", type=Path)
    parser.add_argument("--mode", choices=("inplace", "fork"), default="inplace")
    parser.add_argument("--write", action="store_true", help="apply the changes (default: print the diff)")
    parser.add_argument("--engine", default="docker" if shutil.which("docker") else "podman")
    args = parser.parse_args()

    root = args.project.resolve()
    dockerfiles = find_dockerfiles(root)
    names = Names()
    outputs: list[tuple[Path, str, str]] = []
    for path in dockerfiles:
        original = path.read_text(encoding="utf-8")
        new, used, wired = rewrite(original, names)
        if used or wired:
            target = path if args.mode == "inplace" else fork_path(root, path)
            outputs.append((target, original if args.mode == "inplace" else "", new))

    config = compose_config(root, args.engine)
    overlay, defaults = build_overlay(root, config, dockerfiles, names, args.mode)
    outputs.append((root / OVERLAY, "", overlay))
    outputs.append((root / "enterprise.env.example", "", profile_example(defaults)))

    for target, before, after in outputs:
        label = target.relative_to(root).as_posix()
        if target.exists() and not before:
            before = target.read_text(encoding="utf-8")
        diff = difflib.unified_diff(before.splitlines(), after.splitlines(), f"a/{label}", f"b/{label}", lineterm="")
        print("\n".join(diff) or f"(unchanged) {label}")
        if args.write and after != before:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(after, encoding="utf-8", newline="\n")

    if args.write:
        append_unique(root / ".gitignore", GITIGNORE_LINES, "# Enterprise mirror profile (local, internal URLs)")
        append_unique(root / ".dockerignore", ["enterprise.env", "deploy/enterprise/secrets", "deploy/enterprise/ca"],
                      "# Enterprise mirror profile")
        print(f"\nWritten. Copy enterprise.env.example to enterprise.env, then run:\n"
              f"  {args.engine} compose -f docker-compose.yml -f {OVERLAY} --env-file .env --env-file enterprise.env up -d --build")
    else:
        print("\nDry run: nothing was written. Re-run with --write to apply.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
