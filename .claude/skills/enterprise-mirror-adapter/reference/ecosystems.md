# Ecosystem wiring

How each package manager reaches the internal mirror, how the internal CA is trusted, and how credentials are passed. `parametrize.py` wires pip, uv, npm and go automatically; everything else here is manual.

## Principles

- Profile values (`enterprise.env`) hold URLs only, never credentials.
- Credentials go through build secrets: `RUN --mount=type=secret,id=...`, never `ARG`, `ENV` or a file `COPY`ed into a layer.
- TLS verification stays on. The internal CA is injected, never bypassed.
- ARGs are not inherited across stages: every stage that runs the tool declares its own `ARG`.

## Python (pip, uv)

```dockerfile
ARG PIP_INDEX_URL=https://pypi.org/simple
RUN --mount=type=secret,id=pip_netrc,target=/root/.netrc \
    pip install --no-cache-dir -r requirements.txt
```

- Env read by pip: `PIP_INDEX_URL`, `PIP_CERT`. By uv: `UV_DEFAULT_INDEX`, `SSL_CERT_FILE` (or `UV_NATIVE_TLS=1` to use the system trust store).
- Lockfiles with hashes (`--require-hashes`, `uv sync --frozen`) stay valid when the mirror serves the same files. `uv.lock` records the index URL per package: regenerate with `uv lock --default-index <mirror>` on the internal fork, or keep the lock and rely on the env override.
- Credentials: a `.netrc` (`machine nexus.corp.example login ... password ...`) passed as a secret, build with `docker build --secret id=pip_netrc,src=$HOME/.netrc` or compose `build.secrets`.

## Node (npm)

```dockerfile
ARG NPM_CONFIG_REGISTRY=https://registry.npmjs.org/
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci
```

- Env: `NPM_CONFIG_REGISTRY`, `NODE_EXTRA_CA_CERTS` (CA for Node itself), `NPM_CONFIG_CAFILE`.
- `package-lock.json` has a `resolved` URL per package. npm replaces the registry host for the default registry; if the lock holds `registry.npmjs.org` URLs and the mirror is a different host, set `npm config set replace-registry-host=always` (npm 8.17+, default `npmjs` already rewrites npmjs hosts). For another public host, rewrite the lock once in the internal fork. Integrity hashes do not change.
- Keep `ignore-scripts=true` in `.npmrc`.
- Auth: `.npmrc` with `//nexus.corp.example/repository/npm/:_authToken=...` as a secret.

## Go

`GOPROXY=https://nexus.corp.example/repository/go,off`, `GONOSUMDB`/`GONOSUMCHECK` only for private modules; keep `GOSUMDB` (or mirror it with `GOSUMDB=sum.golang.org https://<proxy>/sumdb`). `GOFLAGS=-mod=readonly`.

## Maven / Gradle (manual)

`settings.xml` with `<mirror><id>corp</id><mirrorOf>*</mirrorOf><url>${MAVEN_MIRROR}</url></mirror>`, credentials in `<server>` entries mounted as a secret (`--mount=type=secret,id=m2settings,target=/root/.m2/settings.xml`). Gradle: init script `~/.gradle/init.gradle` redirecting `repositories`.

## Cargo (manual)

`.cargo/config.toml`: `[source.crates-io] replace-with = "corp"`, `[source.corp] registry = "sparse+https://nexus.corp.example/repository/cargo/"`. Token via `CARGO_REGISTRIES_CORP_TOKEN` as a build secret.

## OS packages (manual, written in the Dockerfile)

Replace the repo definition before the first install, using the profile value as an `ARG`.

```dockerfile
# Alpine
ARG APK_MIRROR=
RUN if [ -n "$APK_MIRROR" ]; then printf '%s/v3.22/main\n%s/v3.22/community\n' "$APK_MIRROR" "$APK_MIRROR" > /etc/apk/repositories; fi \
 && apk add --no-cache <pkg>

# Debian / Ubuntu (deb822 sources on current releases)
ARG APT_MIRROR=
RUN if [ -n "$APT_MIRROR" ]; then sed -i "s#https\?://[^ ]*#${APT_MIRROR}#g" /etc/apt/sources.list.d/debian.sources; fi \
 && apt-get update && apt-get install -y --no-install-recommends <pkg> && rm -rf /var/lib/apt/lists/*

# AlmaLinux / Rocky / UBI
ARG DNF_BASEURL=
RUN if [ -n "$DNF_BASEURL" ]; then \
      sed -i -e 's|^mirrorlist=|#mirrorlist=|' -e "s|^#\?baseurl=https\?://[^/]*/[^ ]*/\$releasever|baseurl=${DNF_BASEURL}/\$releasever|" /etc/yum.repos.d/*.repo; \
    fi \
 && microdnf install -y <pkg> && microdnf clean all
```

Notes:
- Do not run these with `-q`: quiet mode hides repository errors.
- The repo file layout differs per distro and release. Print `/etc/yum.repos.d/*.repo` or `/etc/apk/repositories` in the base image once and write the substitution against what you see; do not trust the `sed` above blindly.
- Keep `gpgcheck=1`. When the mirror re-signs metadata, import its key instead of disabling the check.
- UBI images from `registry.access.redhat.com` ship repos that need entitlement for the non-UBI content; UBI repos are public but should still come from the mirror.
- Authenticated repos: put the credentials in a repo file mounted as a secret (`--mount=type=secret,id=dnf_repo,target=/etc/yum.repos.d/corp.repo`).

## Internal CA

Install it in the trust store and set the runtime variables. Do it in every stage that makes TLS calls.

```dockerfile
COPY deploy/enterprise/ca/corp-ca.pem /usr/local/share/ca-certificates/corp-ca.crt   # Alpine, Debian
RUN update-ca-certificates
# RHEL family: COPY to /etc/pki/ca-trust/source/anchors/corp-ca.pem && update-ca-trust

ENV SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    PIP_CERT=/etc/ssl/certs/ca-certificates.crt \
    NODE_EXTRA_CA_CERTS=/usr/local/share/ca-certificates/corp-ca.crt
```

- On Alpine and minimal images the CA package must be installed first (`ca-certificates`), and installing it needs a repo reachable over a trusted channel. Bootstrap order: copy the CA file, then `apk add ca-certificates`, then `update-ca-certificates`. If the mirror is HTTPS with an internal CA that is not yet trusted, use an HTTP mirror URL for that single bootstrap step only when policy allows, otherwise start from an internal base image that already trusts the CA.
- The CA file is public material, but keep `deploy/enterprise/ca/` gitignored (`parametrize.py` does it) when it reveals an internal PKI name.
- Runtime containers that call internal services (OIDC, LDAPS, SMTP) need the CA too, through the same variables or the application's own CA setting.

## Proxy

`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` as build args (compose `build.args`), never baked as `ENV` into the final image: use a build-stage `ARG` only. Docker has predefined proxy ARGs that are excluded from `docker history`.

## Build secrets in compose

```yaml
services:
  backend:
    build:
      context: ./backend
      secrets: [pip_netrc]
secrets:
  pip_netrc:
    file: ${PIP_NETRC_FILE:-/dev/null}
```

The file lives outside the repository or in the gitignored `deploy/enterprise/secrets/`.

## Verification

- `docker history --no-trunc <image>` shows no URL with credentials and no secret.
- `trivy image --scanners secret <image>` finds nothing.
- Build on a network where only the mirror is reachable (or block public egress with a firewall rule); any remaining direct fetch fails the build, which is the desired result.
