# CIS Docker Benchmark Subset

Container checks aligned on the **CIS Docker Benchmark 1.6.0**, sections 4 (images and build files) and 5 (container runtime). IDs are the benchmark's control numbers; titles and criteria are our own wording. The benchmark text itself is licensed by CIS and is not reproduced here.

This is a verified subset, not a CIS certification or a CIS-CAT result. It automates what the reference stack applies naturally and reports the rest as manual. **The product is never weakened to make a control pass:** when a control conflicts with a skill rule or a working feature, the check fails with severity `info` and the deviation is recorded in `docs/security/threat-model.md`.

## Scope
- **In scope:** every product container of the qa compose project (`-p <slug>-qa`), inspected from the host, and the project's Dockerfiles.
- **Out of scope:** daemon and host sections (1 to 3: host configuration, daemon flags, daemon files). They describe the production host, not the project, and belong to `rootless-quadlet-deploy` on a host the user names and owns. Host OS benchmarks (CIS Alma or RHEL) run with OpenSCAP on RHEL-family images only; there is no OpenSCAP profile for Alpine.
- **Tool containers** (qa-runner, ZAP, identity servers, test PKI) are excluded with `--exclude-service`: they are test equipment, not the product.
- **Profile levels:** CIS assigns each control to Level 1 or Level 2 in the licensed text. This subset does not restate the level per control; it covers the automatable controls of both sections whatever their level.

## Run
After the qa stack is up (procedure step 5), from the project root:
```
python -B .claude/skills/project-qualification/scripts/cis_checks.py --project <slug>-qa \
  --dockerfile backend/Dockerfile --dockerfile frontend/Dockerfile \
  --exclude-service qa-runner --exclude-service zap \
  --out qualification/reports/<run>/artifacts/cis-docker.json
```
The script uses the host `docker` CLI read-only (`ps`, `inspect`, `top`) and the Python standard library; with Podman, alias `docker` to `podman`. It never mounts the engine socket into a container. The output is a list of checks in the `results.json` format: copy it as the `checks` of a category `{"id": "cis", "title": "CIS Docker Benchmark (subset)"}`.

## Automated controls
A control passes only when every product container in scope passes it. One-shot containers (restart `no`, exited, such as `init`) are left out of the controls marked *long-running*.

| ID | Our criterion | Sev | Overlaps |
|---|---|---|---|
| 4.1 | Numeric, non-root `User` | high | DEP-01 |
| 4.6 | Healthcheck defined (long-running) | low | DEP-06 |
| 4.9 | No `ADD` of a non-archive source in the Dockerfiles given | medium | STA |
| 5.4 | `CapDrop` contains `ALL`, `CapAdd` empty | high | DEP-02 |
| 5.5 | Not privileged | critical | DEP-02 |
| 5.6 | No bind mount of a host system path (`/`, `/etc`, `/proc`, `/sys`, `/dev`, `/root`, `/boot`, `/run`, `/usr`, `/var/lib/docker`...) | critical | DEP-03 |
| 5.7 | No `sshd` process (long-running) | high | |
| 5.8 | No published host port below 1024 | medium | DEP-04 |
| 5.10 | Network mode not `host` | high | DEP-04 |
| 5.11 | Memory limit set | medium | DEP-02 |
| 5.12 | CPU shares or CPU limit set | low | see deviations |
| 5.13 | Read-only root filesystem | high | DEP-02 |
| 5.14 | Published ports bound to loopback | medium | DEP-04 |
| 5.15 | Restart policy `on-failure` with 5 retries (long-running) | info | see deviations |
| 5.16 | PID namespace not `host` | high | |
| 5.17 | IPC namespace not `host` | high | |
| 5.18 | No host device | high | DEP-03 |
| 5.20 | No bind mount with shared propagation | medium | |
| 5.21 | UTS namespace not `host` | high | |
| 5.22 | Seccomp not `unconfined` | high | DEP-02 |
| 5.25 | No custom cgroup parent | low | |
| 5.26 | `no-new-privileges` set to true | high | DEP-02 |
| 5.27 | Runtime health status is `healthy` (long-running) | low | DEP-06 |
| 5.28 | Image referenced by digest | info | DEP-05 |
| 5.29 | PIDs limit set | medium | DEP-02 |
| 5.30 | Default `bridge` network not used | low | DEP-04 |
| 5.31 | User namespace mode not `host` | high | |
| 5.32 | No Docker, Podman, containerd or CRI-O socket mounted | critical | DEP-03 |

## Manual controls (reported as `skipped` with the reason)
| ID | Subject | Covered by |
|---|---|---|
| 4.2 | Trusted base images | Default bases (`project-blueprint`), `enterprise-mirror-adapter` |
| 4.3 | No unnecessary packages | DEP-05, image review |
| 4.4 | Images scanned and rebuilt | Trivy image scan (STA, VULN) |
| 4.5 | Content trust | cosign signatures verified at deployment (`rootless-quadlet-deploy`) |
| 4.7 | No lone update instruction | Dockerfile review |
| 4.8 | setuid and setgid bits | Image filesystem review |
| 4.10 | No secrets in Dockerfiles | gitleaks and Trivy secret scans |
| 4.11 | Verified packages | Lockfiles with hashes (`secure-app-scaffolder` §2) |
| 4.12 | Signed artifacts | cosign verification |
| 5.2, 5.3 | AppArmor, SELinux | Production host (`rootless-quadlet-deploy`) |
| 5.9 | Only needed ports | DEP-04 against the specification |
| 5.19 | ulimits | Compose review (`core: 0`) |
| 5.23, 5.24 | `exec` with `--privileged` or as root | Operational rule |

## Conflicts and accepted deviations
Reported, never "fixed" by degrading the product. Each accepted deviation is a line in the threat model.

| Control | Stack rule | Handling |
|---|---|---|
| 5.12 | No CPU limits: many rootless cgroup setups lack the CPU controller, and the first-run guarantee forbids them (`secure-app-scaffolder` §1). | `cpu_shares` is a priority, not a limit, and works everywhere: recommend it as a `rework` task. Never add `cpus:`. |
| 5.15 | `restart: unless-stopped` keeps the service up after a crash loop. | Severity `info`: an accepted deviation. Production restarts come from systemd under Quadlet. |
| 5.28 | Tags in development, digests before production. | Severity `info` on the qa stack; DEP-05 checks the production files. |
| 4.5 | Docker Content Trust (Notary v1) is being retired; the stack signs images with cosign. | Manual: cosign covers it. |
| 5.14 | The qa overlay publishes no port (`ports: !reset []`). | Passes with "no published port"; the production binding is checked by DEP-04 and the Quadlet units. |

## Verdict
`info` failures are listed in the report but do not change the verdict. Critical and high failures make the run `not qualified`, as for every other check. Report the CIS score as automated controls passed out of automated controls run, with the manual controls listed beside it; never as a CIS compliance percentage.
