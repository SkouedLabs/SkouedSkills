# Throwaway Authentication Environment

Used by the SSO checks (SSO-01 to SSO-13) and the SSO-dependent AUTH and AZ checks. Overlay: [compose.qualification-auth.yml](compose.qualification-auth.yml). Everything exists for one run and is removed by `down -v`.

## Principles
- **The product keeps verifying certificates.** A test CA is generated at start into `qualification/ca/` (gitignored), mounted read-only into the runner, and passed to the product through its own CA bundle setting (`BACKEND_CA_BUNDLE` or the project's equivalent). A second, unrelated CA (`other-ca.crt`) proves that an untrusted certificate is refused. `verify=False` is never used, in the harness either.
- **Same URL everywhere.** The OIDC issuer is `https://keycloak:8443/realms/qa` for the backend and for the browser. The browser (Playwright) runs in the runner container on the qa network.
- **Nothing real.** Identities are synthetic (`@qa.example.com`), passwords are random and generated into `qualification/.env` as `QA_USER_PASSWORD`, `QA_KEYCLOAK_ADMIN_PASSWORD`, `QA_LDAP_ADMIN_PASSWORD`. Realm and seed files hold placeholders (`${QA_USER_PASSWORD}`) that are substituted at start, so no password is committed.
- **Pinned images.** Choose images per `secure-app-scaffolder` §2 (maintenance, release history, vulnerability process), pin by digest after the first pull, and record name, version and digest in `environment[]` of the results.
- **No Internet.** The qa networks are internal; images are pulled before the run.

## Test PKI
| File | Use |
|---|---|
| `ca.crt` | Trusted by the runner and the product |
| `keycloak.crt`, `ldap.crt` | Server certificates, SAN = the service name, validity 2 days |
| `other-ca.crt` | Never trusted; used to prove refusal (SSO-01, SSO-06) |

Private keys stay in `qualification/ca/`, mode `0640`, and are deleted with the folder after the run.

## Identities
The same logical users exist in both servers, so the per-role checks are identical for OIDC and LDAPS.

| User | Groups | Purpose |
|---|---|---|
| `qa.admin` | `qa-admins` | Admin role mapping |
| `qa.manager` | `qa-managers` | Intermediate role |
| `qa.user1`, `qa.user2` | `qa-users` | Standard role, object-level isolation between two users |
| `qa.nogroup` | none | No mapped role: refused or minimal role as specified |
| `qa.nested` | `qa-nested` inside `qa-admins` | Nested group handling (LDAP, if specified) |
| `qa.disabled` | `qa-users` | Account disabled in the directory: must be refused (SSO-04, SSO-09) |
| `qa.mfa` | `qa-users` | Required action or second factor, if the IdP is used for MFA |
| `qa.lockme` | `qa-users` | Dedicated to lockout and throttling checks |
| `qa.dot.o'brien`, `qa.unicode.é` | `qa-users` | Special characters in names, DN escaping |

Injection names (`*`, `*)(uid=*`, `admin)(|(uid=*`, `\2a`) are never created: they are sent as login input, and the check is that nobody signs in (SSO-08). The directory also allows anonymous and empty-password binds on purpose, to prove the product refuses them (SSO-09).

## OIDC realm (`qualification/auth/realm-qa.json`, imported at start)
- Realm `qa`, confidential client `qa-app`, authorization code with PKCE `S256` required, redirect URI exactly the product's callback (no wildcard), a second client `qa-other` (for the `aud` check).
- Mappers: `groups` claim from the group membership, `email`, `preferred_username`.
- Short token lifetimes (access 2 min) to exercise expiry and refresh.
- The client secret is generated into `qualification/auth/oidc_client_secret` (gitignored) and read by the product through its `*_FILE` variable.
- Protocol checks (SSO-03) are done by driving the flow with httpx: tamper with `state`, replay a code, present a token minted for `qa-other`.

## LDAPS directory
- Base `dc=qa,dc=example,dc=com`, `ou=people`, `ou=groups`, a read-only bind account for the product, LDAPS on 636 with `ldap.crt`.
- `qualification/auth/seed.ldif.tmpl` holds the entries; the start script substitutes the password hashes. Plain `ldap://` on 389 stays reachable inside the qa network so SSO-06 can prove the product refuses it.
- Checks use the product's "Test connection" action and real sign-ins; the harness reads the directory with `ldap3` only to confirm the expected state.

## Readiness gates (all must pass before an SSO check runs)
1. `qa-pki` completed and `ca.crt` exists.
2. OIDC discovery document answers on the issuer URL, verified with `ca.crt`.
3. An LDAPS bind as the read-only account succeeds, verified with `ca.crt`.
4. The product's "Test connection" for each source succeeds.

A gate that fails makes every dependent check `blocked` with the gate's name, never `pass`.

## Configuration matrix
Run the sign-in checks twice, from environment variables and from the Admin UI, to confirm both sources behave the same (SSO-10). Then restart the backend with an invalid value (`BACKEND_LDAP_URL=http://x`) to check the startup error (SSO-11).

## Outage and teardown
- SSO-05: `docker compose -p <slug>-qa stop keycloak` (or `ldap`), then attempt a sign-in and check the error and the timeout; start it again.
- Teardown removes the servers, their volumes and `qualification/ca/` content; the report keeps only the check results.

## If the product cannot reach the test servers
The SSRF guard rejects private addresses, and compose networks are private. Allowlist the test hosts through the product's own setting. If it has none, mark the SSO checks `blocked` and report the missing setting as a finding, since a deployment on a private network would hit the same wall.
