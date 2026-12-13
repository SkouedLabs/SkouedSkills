---
name: enterprise-mirror-adapter
description: Use when an open-source or generated project must build inside a company network, or when asked to adapt Dockerfiles, base images or package installs to internal repositories ("enterprise registry", "Nexus", "Artifactory", "internal mirror", "air-gapped build", "proxy", "internal CA", "use AlmaLinux/UBI/Rocky instead of Alpine", "rebuild PostgreSQL on UBI"). Inventories every external source (base images, apk/apt/dnf, pip/uv, npm, go, downloads, public hosts in lockfiles), asks which mirrors, base OS per service and CA apply, rewrites the build into a parametrized profile (enterprise.env plus a compose overlay) without hardcoding internal URLs, offers OS substitutions and a PostgreSQL rebuild on UBI or Alma, never disables TLS verification, and verifies that nothing still points at the public Internet.
---

# Enterprise Mirror Adapter

Takes a project that builds from public sources (Docker Hub, PyPI, npm, Alpine/Debian mirrors, GitHub downloads) and makes it build from the company's repositories and registries, optionally on a different base OS.

Security rules from `secure-app-scaffolder` take precedence: TLS verification is never disabled, secrets never enter an image layer or a command line, every image ends with a numeric `USER`, images are pinned by digest before production. `project-blueprint` applies to anything written (README, docs, code style).

## Reference files
- [reference/base-images.md](reference/base-images.md): OS substitution matrix, verified Alma facts, Python 3.14 options, user creation, nginx on RHEL-family, PostgreSQL rebuild recipe.
- [reference/postgres-ubi.Dockerfile](reference/postgres-ubi.Dockerfile): PostgreSQL 18 on an RHEL-family base (built and run on `almalinux:9-minimal`).
- [reference/ecosystems.md](reference/ecosystems.md): per-ecosystem mirror config, OS repo substitution, internal CA, build secrets, proxy, lockfiles.
- [reference/enterprise.env.example](reference/enterprise.env.example): the profile template (URLs only, no credentials).

## When to Use
- The build must use an internal registry or package mirrors.
- The company mandates a base OS (AlmaLinux, Rocky, UBI, Debian) or its own hardened images.
- A build must work with no direct Internet access.
- Auditing a project for hidden public dependencies.

## Design
- **Profile:** `enterprise.env` (gitignored, KEY=VALUE, no credentials) holds internal URLs. `enterprise.env.example` is committed.
- **Overlay:** `docker-compose.enterprise.yml` only reads profile variables with the public values as defaults, so it is safe to commit and the project still builds without the profile.
- **Two modes:**
  - `inplace`: a minimal diff in the Dockerfiles, for an internal fork that stops tracking upstream.
  - `fork`: parametrized copies in `deploy/enterprise/<folder>.Dockerfile`, originals untouched, for a project that keeps tracking upstream.
- Run: `docker compose -f docker-compose.yml -f docker-compose.enterprise.yml --env-file .env --env-file enterprise.env up -d --build` (Compose 2.24+; `podman compose` accepts the same files).

## Workflow

### Step 0. Ask once (skip what the project or user already answered)
1. Which mirrors exist and their URLs: image registry or pull-through prefix, PyPI, npm, Go, Maven, apk, apt, dnf. Which are missing (then the build cannot be fully offline for that ecosystem; say so).
2. **Base OS per service:** keep the default (Alpine), or Debian slim, AlmaLinux/Rocky, UBI, `dhi.io`. Per service, not global: frontend build, backend, frontend runtime and database may differ.
3. PostgreSQL: use the official image through the mirror, or rebuild it on UBI/Alma (PGDG packages mirrored, or source build).
4. Internal CA file and proxy settings.
5. How credentials reach the build (netrc, `.npmrc`, repo file as build secrets). Never ask the user to paste a credential.
6. `fork` or `inplace`; whether upstream is still tracked.

### Step 1. Inventory (read-only)
```
python -B .claude/skills/enterprise-mirror-adapter/scripts/inventory.py <project> [--json]
```
Lists base images, OS and language package installs, downloads, hardcoded URLs, TLS-bypass flags and public hosts recorded in lockfiles. Show the user the summary before changing anything.

### Step 2. Choose base images
Read [base-images.md](reference/base-images.md). For each service state: the new image, the Python/Node/PostgreSQL version it really provides, and the consequences (user creation, healthcheck tool, wheel tags, tmpfs paths, nginx layout, scanner profile). **Distro repositories do not provide Python 3.14 or PostgreSQL 18**: offer the options in the reference and record the chosen deviation. Do not downgrade a major version silently.

### Step 3. Parametrize
```
python -B .claude/skills/enterprise-mirror-adapter/scripts/parametrize.py <project> --mode fork|inplace   # dry run, prints the diff
python -B .claude/skills/enterprise-mirror-adapter/scripts/parametrize.py <project> --mode fork|inplace --write
```
Show the dry-run diff and get confirmation before `--write`; never change upstream files silently. The script turns base images into `ARG` + `FROM ${...}`, wires pip, uv, npm and go to profile keys, writes the overlay and `enterprise.env.example`, and appends `enterprise.env`, `deploy/enterprise/secrets/` and `deploy/enterprise/ca/` to `.gitignore` and `.dockerignore`. The user copies `enterprise.env.example` to `enterprise.env` and fills it.

### Step 4. Manual wiring
Follow [ecosystems.md](reference/ecosystems.md) for what the script does not do: OS repositories (apk, apt, dnf), the internal CA in every stage, authenticated mirrors through `RUN --mount=type=secret`, Maven and Cargo. For an OS change, edit the Dockerfile `FROM` default, the user-creation command, the package commands and the healthchecks, then re-check the hardened compose (`read_only`, tmpfs paths, `cap_drop`).

PostgreSQL rebuild: copy [postgres-ubi.Dockerfile](reference/postgres-ubi.Dockerfile) to `deploy/enterprise/postgres/Dockerfile`, add the PGDG key and the pinned entrypoint script beside it, switch the `db` service to `build:` in the overlay, keep the project's secrets bootstrap and healthcheck.

### Step 5. Lockfiles
Hashes are content-based and stay valid when the mirror serves identical artifacts. Only the registry URLs recorded in `package-lock.json` or `uv.lock` may need rewriting (see ecosystems.md). Do not regenerate a lockfile just to change hosts unless the user agrees: it can change versions.

### Step 6. Verify
1. `python -B .claude/skills/enterprise-mirror-adapter/scripts/inventory.py <project> --profile enterprise.env --check` must report 0 violations.
2. Build with only the mirror reachable (egress blocked or an isolated network). A remaining public fetch must fail.
3. `docker history --no-trunc` and `trivy image --scanners secret`: no URL with credentials, no secret in a layer.
4. Run the stack and `/qualify-project` on the rebuilt images.

State what was and was not verified; a build on an open network proves nothing about the mirror.

### Step 7. Record
- `docs/security/threat-model.md`: every deviation (distro Python or PostgreSQL version, self-built PostgreSQL, mirror trust, CA).
- `docs/progress.md`: decisions, the profile keys, the pinned entrypoint commit and checksum.
- README: a short "Enterprise build" section with the run command and the profile keys (no internal URLs).

## Hard rules
- No `verify=False`, `--no-check-certificate`, `--trusted-host`, `npm config set strict-ssl false`, `curl -k`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, `gpgcheck=0`. Inject the CA or import the repository key instead.
- No credentials in `enterprise.env`, `ARG`, `ENV`, URLs or committed files. Build secrets only.
- Internal hostnames stay out of committed files; the committed overlay carries public defaults only.
- Pin every image by digest before production, from the internal registry.
- A change of OS or version is proposed with its consequences, never applied silently.

## Gotchas
- ARGs do not cross stages: a multi-stage Dockerfile needs the ARG in each stage that uses the tool.
- `microdnf -q` hides repository errors.
- `almalinux:10-minimal` has no `useradd`; `ubi-micro` has no package manager.
- musl wheels are not glibc wheels; reinstall dependencies in the new base.
- A mirror that proxies only some hosts still lets a build reach the public Internet silently if egress is open: test with egress blocked.
- GPG keys for third-party repos (PGDG) must come from the internal store, not be fetched during the build.
