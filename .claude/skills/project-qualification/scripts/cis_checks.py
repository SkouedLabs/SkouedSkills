#!/usr/bin/env python3
"""Automated CIS Docker Benchmark checks for the containers of one compose project.

Read-only: runs `docker ps` and `docker inspect` (and `docker top` for sshd) through the
host CLI. The Docker socket is never mounted into a container. Controls that need a human
or the host daemon are written as `skipped` with the reason, never as `pass`.

Output: a JSON list of checks in the results.json check format, category independent.
Run: python -B cis_checks.py --project <slug>-qa [--dockerfile PATH ...]
         [--exclude-service qa-runner ...] [--out FILE]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

PREFIX = "CIS-DKR"
SENSITIVE_HOST_PATHS = {"/", "/etc", "/proc", "/sys", "/dev", "/root", "/boot", "/run", "/var/run",
                        "/usr", "/bin", "/sbin", "/lib", "/var/lib/docker"}
SOCKETS = ("docker.sock", "podman.sock", "containerd.sock", "crio.sock")
PRIVILEGED_PORT_LIMIT = 1024
LOOPBACK = ("127.0.0.1", "::1")
# Controls that only make sense for long-running services; one-shot containers (init) are left out.
LONG_RUNNING_ONLY = {"4.6", "5.7", "5.15", "5.27"}

# Controls that need a human or the host daemon: id -> (title, reason)
MANUAL = {
    "4.2": ("Base images come from trusted sources", "review of the base image choice; see the enterprise adapter"),
    "4.3": ("No unnecessary packages in the image", "package review of the runtime image"),
    "4.4": ("Images scanned and rebuilt for patches", "covered by the scanner profile (Trivy, OpenSCAP)"),
    "4.5": ("Content trust enabled", "replaced by cosign signatures at deployment; verify outside this check"),
    "4.7": ("No update instruction alone in a Dockerfile", "Dockerfile review"),
    "4.8": ("setuid and setgid bits removed", "filesystem review of the runtime image"),
    "4.10": ("No secrets in Dockerfiles", "covered by the gitleaks and Trivy secret scans"),
    "4.11": ("Only verified packages installed", "lockfile and signature review"),
    "4.12": ("Signed artifacts validated", "cosign verification step of the deployment"),
    "5.2": ("AppArmor profile enabled", "depends on the host LSM; check on the production host"),
    "5.3": ("SELinux options set", "depends on the host LSM; check on the production host"),
    "5.9": ("Only needed ports open", "compare the published ports with the specification"),
    "5.19": ("Default ulimits overridden when needed", "review of the ulimits in compose"),
    "5.23": ("docker exec without --privileged", "operational rule, not a container property"),
    "5.24": ("docker exec without user root", "operational rule, not a container property"),
}


def docker(*args: str) -> str:
    try:
        proc = subprocess.run(["docker", *args], capture_output=True, text=True, check=False)
    except FileNotFoundError:
        sys.exit("docker CLI not found on this host")
    if proc.returncode != 0:
        sys.exit(f"docker {' '.join(args[:2])} failed: {proc.stderr.strip()}")
    return proc.stdout


def inspect_project(project: str) -> list[dict]:
    ids = docker("ps", "-aq", "--filter", f"label=com.docker.compose.project={project}").split()
    if not ids:
        return []
    return json.loads(docker("inspect", *ids))


def is_root(user: str) -> bool:
    if user in ("", "root"):
        return True
    return user.split(":")[0] in ("0", "root")


def numeric_user(user: str) -> bool:
    return bool(re.fullmatch(r"\d+(:\d+)?", user)) and not is_root(user)


def bind_mounts(c: dict) -> list[dict]:
    return [m for m in c.get("Mounts", []) if m.get("Type") == "bind"]


def published(c: dict) -> list[tuple[str, dict]]:
    out = []
    for port, bindings in (c.get("NetworkSettings", {}).get("Ports") or {}).items():
        seen = set()
        for b in bindings or []:
            # The engine lists one binding per address family; keep one per host port and scope.
            key = (b.get("HostPort"), b.get("HostIp") in LOOPBACK)
            if key not in seen:
                seen.add(key)
                out.append((port, b))
    return out


def sshd_running(c: dict) -> bool:
    top = docker("top", c["Id"])
    return any("sshd" in line for line in top.splitlines())


# Each automated control: id -> (title, severity, function(container) -> (status, actual)).
# status is "pass", "fail" or "skipped"; actual is a short observed value or the skip reason.
def automated_controls() -> dict:
    def hc(c):
        t = (c["Config"].get("Healthcheck") or {}).get("Test") or []
        ok = bool(t) and t != ["NONE"]
        return ("pass" if ok else "fail"), ("defined" if ok else "no HEALTHCHECK")

    def user(c):
        u = c["Config"].get("User", "")
        return ("pass" if numeric_user(u) else "fail"), (u or "root (default)")

    def priv(c):
        v = bool(c["HostConfig"].get("Privileged"))
        return ("fail" if v else "pass"), f"privileged={v}"

    def caps(c):
        h = c["HostConfig"]
        drop = [x.upper() for x in (h.get("CapDrop") or [])]
        add = h.get("CapAdd") or []
        ok = "ALL" in drop and not add
        return ("pass" if ok else "fail"), f"drop={drop or '-'} add={add or '-'}"

    def mounts(c):
        bad = []
        for m in bind_mounts(c):
            src = m.get("Source", "").replace("\\", "/")
            if src.rstrip("/") in SENSITIVE_HOST_PATHS or any(src.endswith(s) for s in SOCKETS):
                bad.append(src)
        return ("fail" if bad else "pass"), ("sensitive host path: " + ", ".join(bad) if bad else f"{len(bind_mounts(c))} bind mount(s)")

    def socket(c):
        bad = [m.get("Source", "") for m in bind_mounts(c) if any(m.get("Source", "").endswith(s) for s in SOCKETS)]
        return ("fail" if bad else "pass"), ("engine socket mounted" if bad else "no engine socket")

    def sshd(c):
        if not (c.get("State") or {}).get("Running"):
            return "skipped", "container not running"
        running = sshd_running(c)
        return ("fail" if running else "pass"), ("sshd running" if running else "no sshd")

    def priv_ports(c):
        low = [f"{p}->{b.get('HostPort')}" for p, b in published(c) if b.get("HostPort") and int(b["HostPort"]) < PRIVILEGED_PORT_LIMIT]
        return ("fail" if low else "pass"), (", ".join(low) if low else "no port below 1024")

    def host_iface(c):
        pub = published(c)
        if not pub:
            return "pass", "no published port"
        bad = [p for p, b in pub if b.get("HostIp") not in LOOPBACK]
        return ("fail" if bad else "pass"), ("bound to all interfaces: " + ", ".join(bad) if bad else "bound to loopback")

    def mem(c):
        v = c["HostConfig"].get("Memory") or 0
        return ("pass" if v > 0 else "fail"), (f"{v} bytes" if v else "no memory limit")

    def cpu_priority(c):
        h = c["HostConfig"]
        ok = bool(h.get("CpuShares")) or bool(h.get("NanoCpus"))
        return ("pass" if ok else "fail"), ("cpu shares or limit set" if ok else "no CPU priority set")

    def readonly(c):
        v = bool(c["HostConfig"].get("ReadonlyRootfs"))
        return ("pass" if v else "fail"), f"read-only root={v}"

    def restart(c):
        p = c["HostConfig"].get("RestartPolicy") or {}
        name, retries = p.get("Name", ""), p.get("MaximumRetryCount", 0)
        ok = name == "on-failure" and retries == 5
        return ("pass" if ok else "fail"), f"restart={name or 'no'}" + (f":{retries}" if name == "on-failure" else "")

    def ns(key, label):
        def f(c):
            v = c["HostConfig"].get(key) or ""
            return ("fail" if v == "host" else "pass"), f"{label}={v or 'private'}"
        return f

    def devices(c):
        d = c["HostConfig"].get("Devices") or []
        return ("fail" if d else "pass"), (f"{len(d)} device(s)" if d else "no devices")

    def propagation(c):
        bad = [m.get("Destination", "") for m in bind_mounts(c) if m.get("Propagation") in ("shared", "rshared")]
        return ("fail" if bad else "pass"), ("shared propagation: " + ", ".join(bad) if bad else "no shared propagation")

    def seccomp(c):
        bad = any("seccomp=unconfined" in o for o in c["HostConfig"].get("SecurityOpt") or [])
        return ("fail" if bad else "pass"), ("seccomp=unconfined" if bad else "default or custom seccomp")

    def cgroup(c):
        parent = c["HostConfig"].get("CgroupParent") or ""
        return ("pass" if not parent else "fail"), (f"CgroupParent={parent}" if parent else "default cgroup")

    def nnp(c):
        ok = any(o in ("no-new-privileges", "no-new-privileges:true", "no-new-privileges=true")
                 for o in c["HostConfig"].get("SecurityOpt") or [])
        return ("pass" if ok else "fail"), ("no-new-privileges set" if ok else "no-new-privileges missing")

    def health_running(c):
        h = (c.get("State") or {}).get("Health") or {}
        s = h.get("Status", "")
        if s == "healthy":
            return "pass", "healthy"
        if s == "unhealthy":
            return "fail", "unhealthy"
        if not s:
            return "fail", "no health status (no healthcheck)"
        return "skipped", f"health status '{s}'"

    def pids(c):
        v = c["HostConfig"].get("PidsLimit") or 0
        return ("pass" if v > 0 else "fail"), (f"pids limit {v}" if v > 0 else "no PIDs limit")

    def default_bridge(c):
        v = c["HostConfig"].get("NetworkMode") or ""
        return ("fail" if v == "bridge" else "pass"), (f"network={v}")

    def pinned(c):
        img = c["Config"].get("Image", "")
        return ("pass" if "@sha256:" in img else "fail"), ("digest pinned" if "@sha256:" in img else "tag only: " + img)

    return {
        "4.1": ("Container runs as a numeric non-root user", "high", user),
        "4.6": ("HEALTHCHECK defined", "low", hc),
        "5.4": ("Linux capabilities dropped, none added", "high", caps),
        "5.5": ("No privileged container", "critical", priv),
        "5.6": ("No sensitive host path mounted", "critical", mounts),
        "5.7": ("sshd not running in the container", "high", sshd),
        "5.8": ("No privileged port published", "medium", priv_ports),
        "5.10": ("Host network namespace not shared", "high", ns("NetworkMode", "network")),
        "5.11": ("Memory limit set", "medium", mem),
        "5.12": ("CPU priority set", "low", cpu_priority),
        "5.13": ("Read-only root filesystem", "high", readonly),
        "5.14": ("Published ports bound to a specific interface", "medium", host_iface),
        "5.15": ("Restart policy on-failure with 5 retries", "info", restart),
        "5.16": ("Host PID namespace not shared", "high", ns("PidMode", "pid")),
        "5.17": ("Host IPC namespace not shared", "high", ns("IpcMode", "ipc")),
        "5.20": ("Mount propagation not shared", "medium", propagation),
        "5.21": ("Host UTS namespace not shared", "high", ns("UTSMode", "uts")),
        "5.22": ("Default seccomp profile not disabled", "high", seccomp),
        "5.25": ("Cgroup not overridden", "low", cgroup),
        "5.26": ("No new privileges", "high", nnp),
        "5.27": ("Health checked at runtime", "low", health_running),
        "5.28": ("Image pinned by digest", "info", pinned),
        "5.29": ("PIDs limit set", "medium", pids),
        "5.30": ("Default bridge not used", "low", default_bridge),
        "5.31": ("Host user namespace not shared", "high", ns("UsernsMode", "userns")),
        "5.32": ("Engine socket not mounted in a container", "critical", socket),
        "5.18": ("No host device exposed", "high", devices),
    }


def dockerfile_checks(paths: list[Path]) -> list[dict]:
    if not paths:
        return [skip_check("4.9", "Use COPY instead of ADD", "no Dockerfile given")]
    problems = []
    for path in paths:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            m = re.match(r"\s*ADD\s+(\S+)", line, re.IGNORECASE)
            if m and not re.search(r"\.(tar|tar\.gz|tgz|tar\.xz|tar\.bz2)$", m.group(1), re.IGNORECASE):
                problems.append(f"{path.name}:{n}")
    if problems:
        return [{"id": f"{PREFIX}-4.9", "title": "Use COPY instead of ADD", "status": "fail", "severity": "medium",
                 "steps": "ADD without archive auto-extraction in " + ", ".join(paths_names(paths)),
                 "actual": ", ".join(problems)}]
    return [{"id": f"{PREFIX}-4.9", "title": "Use COPY instead of ADD", "status": "pass", "severity": "medium",
             "steps": "static scan of " + ", ".join(paths_names(paths)), "actual": "no ADD of a non-archive source"}]


def paths_names(paths: list[Path]) -> list[str]:
    return [p.name for p in paths]


def skip_check(cid: str, title: str, reason: str, severity: str = "info") -> dict:
    return {"id": f"{PREFIX}-{cid}", "title": f"{title} (CIS {cid})", "status": "skipped",
            "severity": severity, "reason": reason}


def service_of(c: dict) -> str:
    return (c["Config"].get("Labels") or {}).get("com.docker.compose.service", "")


def is_one_shot(c: dict) -> bool:
    policy = (c["HostConfig"].get("RestartPolicy") or {}).get("Name", "") or "no"
    return policy == "no" and not (c.get("State") or {}).get("Running")


def run(project: str, dockerfiles: list[Path], excluded: set[str]) -> list[dict]:
    containers = [c for c in inspect_project(project) if service_of(c) not in excluded]
    checks: list[dict] = []
    controls = automated_controls()
    for cid, (title, severity, fn) in controls.items():
        if not containers:
            checks.append(skip_check(cid, title, f"no container in compose project {project}", severity))
            continue
        results = []
        for c in containers:
            if cid in LONG_RUNNING_ONLY and is_one_shot(c):
                continue
            status, actual = fn(c)
            results.append((c["Name"].lstrip("/"), status, actual))
        failing = [f"{n}: {a}" for n, s, a in results if s == "fail"]
        skipped = [f"{n}: {a}" for n, s, a in results if s == "skipped"]
        passing = sorted({f"{n}: {a}" for n, s, a in results if s == "pass"})
        base = {"id": f"{PREFIX}-{cid}", "title": f"{title} (CIS {cid})", "severity": severity,
                "steps": f"docker inspect of {len(containers)} container(s) in {project}"}
        if not results:
            checks.append({**base, "status": "skipped", "reason": "only one-shot containers in scope"})
        elif failing:
            checks.append({**base, "status": "fail", "actual": "; ".join(failing)})
        elif skipped:
            checks.append({**base, "status": "skipped", "reason": "; ".join(skipped)})
        else:
            checks.append({**base, "status": "pass", "actual": "; ".join(passing)})
    checks.extend(dockerfile_checks(dockerfiles))
    for cid, (title, reason) in MANUAL.items():
        checks.append(skip_check(cid, title, f"manual control: {reason}"))
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", required=True, help="compose project name (for example <slug>-qa)")
    parser.add_argument("--dockerfile", action="append", default=[], type=Path,
                        help="Dockerfile to scan for ADD (repeatable)")
    parser.add_argument("--exclude-service", action="append", default=[],
                        help="compose service that is a test tool, not part of the product (repeatable)")
    parser.add_argument("--out", type=Path, help="write the JSON list here instead of stdout")
    args = parser.parse_args()
    checks = run(args.project, args.dockerfile, set(args.exclude_service))
    text = json.dumps(checks, indent=2, ensure_ascii=False)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
