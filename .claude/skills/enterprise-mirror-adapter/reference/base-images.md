# Base image substitution

Which base OS replaces which default, and what changes with it. Facts marked *(verified)* were checked by pulling and running the image; the rest must be verified on the target mirror before relying on it.

## Matrix

| Default | Alpine | Debian slim | AlmaLinux / Rocky minimal | UBI minimal / micro | `dhi.io` |
|---|---|---|---|---|---|
| Package manager | `apk` | `apt-get` | `microdnf` (minimal), `dnf` (full) | `microdnf`; none in `ubi-micro` | none at runtime; `-dev` variants for build |
| libc | musl | glibc | glibc | glibc | glibc or musl per image |
| Python wheels | `musllinux` | `manylinux` | `manylinux` | `manylinux` | per image |
| Shell in image | `sh` (busybox) | `bash`, `sh` | `bash`, `sh` *(verified)* | `bash` in minimal, none in micro | none |
| Create a user | `adduser -D -u 10001 app` | `useradd -r -u 10001 -M app` | Alma 9: `useradd -r -M -u 10001 -s /sbin/nologin app` *(verified)*. Alma 10 minimal: no `useradd` *(verified)* | `useradd` in minimal, none in micro | not needed, a nonroot user ships |
| OS repo to mirror | `APK_MIRROR` | `APT_MIRROR` | `DNF_BASEURL` (BaseOS, AppStream, CRB) | `DNF_BASEURL` (UBI repos) | none |
| Scanner profile | Trivy only, OpenSCAP has no Alpine profile | CIS Debian | CIS / ANSSI RHEL-family profile | CIS / ANSSI RHEL-family profile | vendor attestations |

## What each default maps to

| Service | Default image | Typical enterprise request | Notes |
|---|---|---|---|
| Backend | `python:3.14-alpine` | Alma or UBI + Python | Distro Python is older, see below |
| Frontend build | `node:26-alpine` | Alma or UBI + Node | Build stage only, never shipped. Node 26 is not in distro repos either; copy from a mirrored `node` image |
| Frontend runtime | `nginxinc/nginx-unprivileged:stable-alpine` | UBI nginx | Paths and unprivileged config differ, see below |
| Database | `postgres:18-alpine` | PostgreSQL on UBI or Alma | Rebuild recipe below |

Cheapest option, no OS change: keep the default image but pull it through the internal registry (`PYTHON_IMAGE=registry.corp.example/dockerhub/python:3.14-alpine`). Change the OS only when policy requires it.

## Versions in distro repositories *(verified on 2026-12)*

| Image | Python | PostgreSQL |
|---|---|---|
| `almalinux:10-minimal` (10.3) | 3.12.16 | 16.16 |
| `almalinux:9-minimal` (9.9) | distro default, older than 3.12 | older than 16 |

Neither ships Python 3.14 or PostgreSQL 18. Pick one and record it in `docs/security/threat-model.md` and `docs/progress.md`:

1. **Accept the distro version.** Check the project supports it (`requires-python`, syntax such as `except*` or template strings needs 3.14 or 3.11). Record the deviation from the 3.14 default.
2. **Copy Python from a mirrored official image** in a multi-stage build: `COPY --from=${PYTHON_IMAGE} /usr/local /usr/local` (glibc `python:3.14-slim` as the source when the target is glibc; never copy from an Alpine image into a glibc one, musl binaries do not run).
3. **python-build-standalone** archive hosted in the internal artifact store, verified by sha256, unpacked to `/opt/python`.
4. **Source build** in a builder stage from a mirrored tarball (needs the toolchain in the build stage only).

## User creation after an OS change

The hardened rule stays: every image ends with a numeric `USER`.

```dockerfile
# Alpine
RUN adduser -D -H -u 10001 app
# Alma 9, UBI minimal, Debian
RUN useradd -r -M -u 10001 -s /sbin/nologin app
# Alma 10 minimal (no useradd) or any image without it
RUN echo 'app:x:10001:10001::/nonexistent:/sbin/nologin' >> /etc/passwd \
 && echo 'app:x:10001:' >> /etc/group
USER 10001:10001
```

## Checks after an OS change

- Healthchecks: `wget` exists on Alpine busybox but not on minimal Alma/UBI; use `curl` (install it) or a Python one-liner for the backend.
- Hardened compose `tmpfs` paths: `/run/postgresql` on Debian and Alpine images, `/var/run/postgresql` on PGDG layouts (a symlink to `/run/postgresql` on RHEL-family). Mount both when unsure. nginx needs writable `/tmp`, plus its cache and pid dirs.
- SELinux hosts: named volumes need no label; bind mounts need `:z` or `:Z`.
- Wheels: a lockfile built for musl does not guarantee a manylinux wheel exists for the same version; run the lockfile install again in the new base. Packages that compiled on Alpine may now install a prebuilt wheel.
- Scanners: rerun Trivy and the OpenSCAP profile of the new OS, the finding list changes completely.
- Run the qualification (`/qualify-project`) on the rebuilt stack.

## nginx on UBI / Alma

The `nginxinc/nginx-unprivileged` config assumes its own paths. For a distro nginx:

- Install `nginx` from the mirrored AppStream (or a UBI nginx image from the internal registry).
- Run on port 8080/8443, set `pid /tmp/nginx.pid;`, `error_log /dev/stderr;`, `access_log /dev/stdout;`, and point `client_body_temp_path`, `proxy_temp_path`, `fastcgi_temp_path`, `uwsgi_temp_path`, `scgi_temp_path` to `/tmp`.
- Replace the packaged `/etc/nginx/nginx.conf` with the project's `deploy/nginx/nginx.conf`; it must not rely on `/etc/nginx/conf.d/default.conf` of the original image.
- `chown` only what must be writable, run as `USER 10001:10001`, read-only root with tmpfs.
- The TLS hybrid group `X25519MLKEM768` needs OpenSSL 3.5+; distro nginx may not have it. Verify with `openssl version` and `nginx -V`; if missing, drop the group (record the deviation) or terminate TLS on the host proxy (`reverse-proxy-hardening`).

## Rebuilding PostgreSQL on UBI / Alma

Skeleton: [postgres-ubi.Dockerfile](postgres-ubi.Dockerfile). It keeps the behaviour of the official image (the same `docker-entrypoint.sh`, `/docker-entrypoint-initdb.d`, `POSTGRES_PASSWORD_FILE`) so the project compose file and its secrets bootstrap keep working.

Two sourcing options, choose with the user:

| Option | How | Notes |
|---|---|---|
| **PGDG packages** (default) | Mirror `download.postgresql.org/pub/repos/yum/18/redhat/rhel-<N>-x86_64` in Nexus/Artifactory as a yum proxy, install `postgresql18-server` | Needs the PGDG GPG key, import it from the internal store and keep `gpgcheck=1`. Repo availability for RHEL 10 *(verified: HTTP 200)*. |
| **Source build** | Mirror the `postgresql-18.x.tar.bz2` tarball in the artifact store, verify its sha256 from the project's published checksum, build in a builder stage, copy `/usr/local/pgsql` to the runtime stage | No third-party repo, bigger build, you own the patch cadence. |

Rules:
- Runtime stage has `bash` (the entrypoint needs it), `glibc-langpack-en`, `tzdata`, no compiler.
- Numeric non-root user (for example 10001), `PGDATA=/var/lib/postgresql/data` on a named volume.
- The entrypoint of the official image uses `gosu` to drop privileges from root. When the container already starts as the non-root user, the script skips `gosu`; set `USER 10001:10001` and do not install `gosu`.
- Pin the entrypoint script by commit and sha256 (see the skeleton); keep a copy in `deploy/enterprise/postgres/` instead of downloading at build time when the build network has no GitHub access.
- The compose service switches to `build:` with this Dockerfile (in the overlay), keeps `read_only`, `cap_drop: ALL`, tmpfs for `/run/postgresql` and `/tmp`, and the same healthcheck (`pg_isready`).
- Major version is part of the data directory contract: a rebuilt image on an existing volume must use the same major version.
- Treat as a deviation in the threat model: you now own patching of the database image.
