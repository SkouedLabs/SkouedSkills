# Test Catalogue

One row per check. IDs are stable: reports from different runs compare by ID, and harness tests are named after them (`test_api_06_...`).

- **Lvl:** `B` baseline (every run, ASVS L1), `S` standard (ASVS L2, the default), `R` reinforced (ASVS L3, sensitivity level 3, or the intrusive level chosen by the user).
- **Sev:** default severity when the check fails. Raise it when the specification makes the case more serious (personal data, admin function, Internet exposure). Lower it only with a reason written in the check's `actual` field.
- **(if …):** the check applies only when the project has the feature. Otherwise it is left out of the report, not marked `skipped`.
- Rows taken from [security-tests.md](../../secure-app-scaffolder/reference/security-tests.md) are covered by FUN-03 (the backend's own suite). The harness checks them again from outside only where the outside view adds something (cookies as the browser sees them, headers through the proxy).

## Static (STA)
| ID | Check | Pass when | Sev | Lvl |
|---|---|---|---|---|
| STA-01 | Python dependencies (`pip-audit` on the lockfile) | No known vulnerability rated high or critical | high | B |
| STA-02 | JavaScript dependencies (`npm audit --audit-level=high`, production and dev) | Exit code 0 | high | B |
| STA-03 | Dockerfiles and compose files (`trivy config`) | No high or critical misconfiguration | medium | B |
| STA-04 | SAST (`semgrep` or `bandit`, `eslint-plugin-security`) | No high finding; no `subprocess`, `os.system`, `shell=True`, `pickle`, `yaml.load`, `eval`, `verify=False`, `rejectUnauthorized: false`, `dangerouslySetInnerHTML` on untrusted data | high | B |
| STA-05 | Secrets in tree and full history (`gitleaks`) | No finding | critical | B |
| STA-06 | Locked installs | Lockfiles committed; Dockerfiles use `npm ci` and `--require-hashes` or `uv sync --frozen` | medium | S |
| STA-07 | Image users | Every Dockerfile ends with a numeric `USER` | high | B |
| STA-08 | Implementation-gap search (SKILL §4) | Every candidate is confirmed or dismissed by a runtime check | info | B |
| STA-09 | Configuration documented | Every variable read by the code is in `.env.example` and the README table, and the reverse | low | S |
| STA-10 | Air-gapped assets | No CDN, external font, analytics or remote URL in frontend sources or the built bundle | medium | S |
| STA-11 | Built bundle | No source map, no secret, no internal hostname or IP in the production assets | high | S |

## Functional (FUN)
| ID | Check | Pass when | Sev | Lvl |
|---|---|---|---|---|
| FUN-01 | Backend suite (`docker compose run --rm backend pytest`) | All tests pass | high | B |
| FUN-02 | Frontend suite (`docker compose run --rm frontend npm test`) | All tests pass | medium | B |
| FUN-03 | Security matrix of `secure-app-scaffolder` | Each row has a test in `backend/tests/security/` and it passes; a missing row is a `missing` gap | high | B |
| FUN-04 | Traceability | Each acceptance criterion of each feature has at least one check, and the check passes; must → high, should → medium, could → low | per priority | B |
| FUN-05 | Claimed features | Every feature marked done in `docs/progress.md` passes its checks | high | B |
| FUN-06 | Existing end-to-end suite (`frontend/e2e/`) | All tests pass | medium | S |
| FUN-07 | Embedded help | Every page opens its help section from `(?)`; no broken help link | low | S |
| FUN-08 | Data view states | Each data view shows a loading state, an empty state with its action, and an error state (API answer intercepted) | low | S |
| FUN-09 | Functional plan exists | `qualification/test-plan.md` ([template](test-plan.md)) lists every acceptance criterion of the specification with a test ID or a reason in Exclusions | medium | B |
| FUN-10 | Operations × roles (plan §2) | Each allowed operation returns the documented result, persisted in the database and audited when the specification says so | per priority | B |
| FUN-11 | Data variations (plan §3) | Valid boundary values are accepted and stored unchanged (Unicode round trip); invalid ones get `422` with a field error | medium | S |
| FUN-12 | State transitions (plan §4) | Allowed transitions succeed; forbidden ones are refused (`409` or `422`) and leave the object unchanged | high | S |
| FUN-13 | Error paths (plan §5) | Each documented error and dependency outage gives the documented behaviour; concurrent edits lose no update | medium | S |
| FUN-14 | User journeys (plan §6) | Each journey completes in the UI and its result is visible in the API and in the database | high | S |
| FUN-15 | Lists (plan §7) | Pagination returns each row once across pages; each sort and filter gives the same rows as the equivalent database query; exports match the list | medium | S |

Checks generated from the plan use the ID `FUN-<feature>-<n>` and carry `feature` and `criterion`; FUN-10 to FUN-15 summarise them per plan section.

## API (API)
Run per role with the seeded dataset. Every request goes through the TLS entry point, like a browser.

| ID | Check | Pass when | Sev | Lvl |
|---|---|---|---|---|
| API-01 | Route inventory | Every route in the code is in the OpenAPI document (decoy paths excepted); the interactive documentation is off or admin-only in the production configuration | low | S |
| API-02 | Schema conformance (Schemathesis, positive data) | Every operation returns a documented status and a body matching its schema | medium | S |
| API-03 | Lifecycle per resource | create → read → list contains it → update → read shows it → delete → read returns 404 | high | B |
| API-04 | Invalid input (Schemathesis negative data, missing, wrong type, too long, unknown field) | 422 in the standard error format; never 500 | medium | B |
| API-05 | Filters and search | Each documented filter narrows the result correctly on the seeded data; empty result is 200 with an empty list | medium | S |
| API-06 | Pagination and page size | First, middle, last and beyond-last pages are consistent; page size over the maximum is clamped or 422 | medium | B |
| API-07 | Sorting | Each allowed column sorts both ways; an unknown column or an injection string is 422 | medium | S |
| API-08 | Boundary values | Empty, maximum length, accents, CJK, right-to-left, emoji, surrounding spaces, zero, negative, far dates, time zones: stored and returned unchanged or rejected with 422 | medium | S |
| API-09 | Idempotency | Same key and body → one write and the same response; same key, other body → 422 | high | B |
| API-10 | Concurrent updates (if the specification requires it) | Two simultaneous updates: one wins or 409; never a silent lost update where the specification forbids it | medium | S |
| API-11 | Error format | Every 4xx and 5xx uses `{"error": {"code", "message", "request_id"}}`; no stack trace, no framework version | medium | B |
| API-12 | Cache control | Authenticated responses carry `Cache-Control: no-store` | low | S |
| API-13 | Request limits | Body over the limit → 413; deep JSON or huge arrays → 413 or 422; no timeout of the worker | medium | S |
| API-14 | Exports (if any) | Content matches the filtered data; cells starting with `=`, `+`, `-`, `@`, tab or CR are prefixed with `'` | medium | B |
| API-15 | Uploads (if any) | Allowed file accepted; wrong magic bytes, oversized, path in the name rejected; downloads with `Content-Disposition: attachment` and `nosniff` | high | B |
| API-16 | Outbound notifications (if any) | "Send test" reaches the capture receiver of the qa stack; webhook signature verifies with the shared secret | medium | S |
| API-17 | MCP (if any) | Tools follow the caller's permissions; admin MCP is off by default; a destructive tool without `confirm` is refused; calls are audited | high | S |
| API-18 | Response time | Median and p95 of 20 sequential calls per main operation, compared with the specification's target (no load test) | low | S |

## UI (UI)
Matrix: each route × viewports 320, 375, 768, 1024 and 1440 px wide × light and dark, for each role that sees the route. Screenshots are saved for each cell of the matrix.

| ID | Check | Pass when | Sev | Lvl |
|---|---|---|---|---|
| UI-01 | Page health | No uncaught exception, no console error, no failed request other than the ones the check expects | medium | B |
| UI-02 | Page overflow (`overflow-check.js`, `pageOverflow`) | No horizontal page scroll at any width (WCAG 2.2 reflow at 320 px) | medium | B |
| UI-03 | Element overflow (`overflow-check.js`, `items`) | No element beyond the viewport outside a scroll container, no clipped content; low, or medium when an action or a value is hidden | low | B |
| UI-04 | Long content | With the long-content dataset (200-character names, unbroken strings, long emails), layouts hold and truncated text has its full value available | low | S |
| UI-05 | Accessibility (axe-core) | No serious or critical violation, in both themes | medium | B |
| UI-06 | Keyboard | Every control reachable with Tab, focus visible, no trap; `Esc` closes dialogs; `Ctrl+K` and `/` work | medium | S |
| UI-07 | App shell | Top bar, sidebar (at most 7 items, admin group for admins only), breadcrumb, one primary action; drawer below 1024 px (`project-blueprint` §3) | low | S |
| UI-08 | URL state | Filters, sort, page and tab are in the URL; reload and Back restore the view | low | S |
| UI-09 | Forms | Required fields marked, validation on blur, server errors on the field, submit disabled while sending, unsaved-changes warning | low | S |
| UI-10 | Themes | Light and dark render with no unreadable text; the default follows the system; the choice is remembered | low | S |
| UI-11 | Text and locale | No UI string outside `locales/`; dates and numbers formatted with `Intl` | low | S |
| UI-12 | Session warning | Warning 2 minutes before expiry; "Stay signed in" extends the session | low | S |
| UI-13 | No external request | Every request made by the browser goes to the application origin | medium | S |
| UI-14 | CSP in practice | No `securitypolicyviolation` event on any page | medium | B |

## Authentication (AUTH)
| ID | Check | Pass when | Sev | Lvl |
|---|---|---|---|---|
| AUTH-01 | Sign-in and cookie | `__Host-session` with `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`, no `Domain`; the session ID changes at sign-in | high | B |
| AUTH-02 | Account enumeration | Unknown user and wrong password give the same status and body; median timing differs by less than 50 ms over 20 attempts each | medium | S |
| AUTH-03 | Throttling | Repeated failures slow down or return 429 per account and per IP; the account works again after the window | medium | B |
| AUTH-04 | Password policy | Under 12 characters and common passwords refused; 64 characters and more accepted; no composition rule | medium | B |
| AUTH-05 | Password reset | Same response for unknown accounts; token single use and expired after 30 minutes; all sessions revoked after the reset | high | B |
| AUTH-06 | Password change | Other sessions of the user are revoked | high | B |
| AUTH-07 | TOTP | Enrollment and sign-in work; the same code used twice is refused; recovery codes work once | high | B |
| AUTH-08 | WebAuthn (if offered) | Registration and sign-in with a virtual authenticator | medium | S |
| AUTH-09 | Admin MFA enforcement | Enforced: an admin without a second factor gets 403 on `/api/v1/admin/*` and is sent to enrollment; not enforced: reachable | high | B |
| AUTH-10 | Bootstrap admin | Empty or weak password stops the first start; a second start ignores it; password change forced at first sign-in; password absent from logs | high | B |
| AUTH-11 | Sign-out and session list | The old cookie is refused after sign-out; the user lists and revokes sessions | medium | B |
| AUTH-12 | Session fixation | A session identifier set before sign-in is not valid after it | high | S |
| AUTH-13 | Session lifetime | Admin idle 1 h and absolute 8 h, user lifetimes per specification (short values set in the qa environment) | medium | S |
| AUTH-14 | Redirect after sign-in | `next=//evil.example`, `https://evil.example`, `/\evil.example` refused | medium | B |
| AUTH-15 | API keys (if any) | Shown once, stored hashed, scope enforced, expired or revoked key → 401, last-used date updated | high | S |
| AUTH-16 | Admin CLI | `admin create`, `set-password --password-stdin` and `reset-mfa` work; a password in the arguments is refused | medium | S |
| AUTH-17 | Re-authentication | Role change, key creation, export and user deletion ask for recent authentication | medium | S |
| AUTH-18 | New sign-in notice | Admin sign-in from an unknown context notifies and restricts destructive actions until MFA | low | R |

## Identity servers (SSO)
Against the throwaway servers of [auth-test-env.md](auth-test-env.md).

| ID | Check | Pass when | Sev | Lvl |
|---|---|---|---|---|
| SSO-01 | OIDC certificate verification | "Test connection" succeeds with the qa CA configured and fails with another CA | critical | B |
| SSO-02 | OIDC sign-in per role | Code flow with PKCE in the browser for each identity; groups mapped to the expected roles | high | B |
| SSO-03 | OIDC protocol checks | Tampered `state` refused; reused authorization code refused; ID token for another client (`aud`) refused | high | S |
| SSO-04 | OIDC account changes | Disabled user refused; user removed from a group loses the role at next sign-in | medium | S |
| SSO-05 | Identity server down | Clear error within the timeout; local or break-glass admin still works as specified | medium | S |
| SSO-06 | LDAPS certificate verification | "Test connection" succeeds with the qa CA and fails with another CA and with plain `ldap://` | critical | B |
| SSO-07 | LDAP sign-in per role | Each identity signs in; groups (and nested groups if specified) mapped to roles | high | B |
| SSO-08 | LDAP injection | User names `*`, `*)(uid=*`, `admin)(|(uid=*`, `\2a`, `qa.user1)(cn=*` sign nobody in and match no other entry | critical | B |
| SSO-09 | LDAP bad credentials | Wrong password, disabled entry and empty password refused (the qa server accepts unauthenticated binds on purpose) | critical | B |
| SSO-10 | Configuration sources | Setting defined by environment is read-only in the Admin UI and 409 through the API; secrets never returned by GET | high | B |
| SSO-11 | Invalid configuration | Invalid `BACKEND_OIDC_*` or `BACKEND_LDAP_*` stops startup with a clear message naming the variable | medium | S |
| SSO-12 | Provisioning | Auto-provisioning on creates the user with the mapped role; off refuses unknown users | medium | S |
| SSO-13 | Audit of SSO changes | Each configuration change is in the audit trail | low | S |

## Authorization (AZ)
| ID | Check | Pass when | Sev | Lvl |
|---|---|---|---|---|
| AZ-01 | Deny by default | Every non-public route returns 401 without a session; every route declares a permission | critical | B |
| AZ-02 | Operation × role matrix | Each role gets exactly the expected status on each operation, from the roles table of the specification | high | B |
| AZ-03 | Object-level access | User A reading, changing or deleting user B's object by ID gets 404; lists, search and exports never contain B's objects | critical | B |
| AZ-04 | Mass assignment | `role`, `owner_id`, `is_admin`, `tenant_id` in a body → 422 and nothing changes | critical | B |
| AZ-05 | Admin functions | Non-admins get 403 or 404 on every `/api/v1/admin/*` route and admin action, whatever the UI shows | critical | B |
| AZ-06 | Tenant isolation (if multi-tenant) | AZ-03 across tenants, including search, exports and RAG | critical | B |
| AZ-07 | Privilege changes | Session rotated on role change; a demoted user loses the rights on the next request | high | S |
| AZ-08 | Zero-trust attributes (sensitivity 3) | Sensitive resources refused to a session without MFA or too old; the policy fails closed | high | R |
| AZ-09 | Four-eyes approval (if specified) | Escalation to admin waits for a second admin | medium | S |

## Data (DATA)
Run from the host with `docker compose -p <slug>-qa exec db ...` and the app CLI. Canary values are unique strings (`qa-canary-<run>-<field>`) seeded through the API.

| ID | Check | Pass when | Sev | Lvl |
|---|---|---|---|---|
| DATA-01 | Encryption at rest | No canary of an encrypted field appears in any table (text cast of every column), a `pg_dump`, the logs or a backup; the same value stored twice gives different ciphertexts | critical | B |
| DATA-02 | Blind index | Search on an encrypted searchable field works; the stored index differs from a plain SHA-256 of the value | medium | S |
| DATA-03 | Password hashes | Every hash starts with `$argon2id$` with `m` ≥ 19456 and `t` ≥ 2 | high | B |
| DATA-04 | Master key placement | The key is in no table, no dump, no backup and not in the database container's environment; a `key_version` column exists | critical | B |
| DATA-05 | Database transport and auth | The app's connections use TLS (`pg_stat_ssl`); `password_encryption` is `scram-sha-256` | high | S |
| DATA-06 | Database roles | Runtime role is not superuser, cannot run DDL, has `INSERT` and `SELECT` only on the audit table; `statement_timeout` set | high | S |
| DATA-07 | Audit trail | Sign-in, failure, MFA change, role change, configuration change, export, API key and decoy hit each produce an entry; the chain verifies; one modified row makes verification fail | high | B |
| DATA-08 | Logs | No password, token, session ID or canary secret; JSON with `request_id`; a CR/LF in a user value does not create a log line | high | B |
| DATA-09 | PII masking toggle | When on, PII canaries are masked in logs | low | S |
| DATA-10 | Backups | Backup files contain no canary in clear; the backup key is not beside the backup | high | S |
| DATA-11 | Personal data rights | User export contains that user's data only; deletion removes or anonymizes it; purge jobs remove expired data | medium | S |
| DATA-12 | Hygiene jobs | Expired sessions, reset tokens and idempotency keys are purged | low | S |

## Vulnerabilities (VULN)
Payload corpora live in `qualification/datasets/payloads/`. Each payload carries the run ID so a hit can be traced.

| ID | Check | Pass when | Sev | Lvl |
|---|---|---|---|---|
| VULN-01 | XSS (reflected, stored, DOM) | Payloads in every text field and query parameter are shown as text on every page that displays them; no dialog, no marker set by the payload | high | B |
| VULN-02 | SQL injection (payload suite) | No 500, no result difference between neutral and payload values, no delay with time-based payloads | critical | B |
| VULN-03 | SQL injection (sqlmap, risk ≤ 2) | No injection confirmed on list, search and filter parameters | critical | R |
| VULN-04 | Template injection | `{{7*7}}`, `${7*7}`, `<%= 7*7 %>` in values rendered by the server (emails, exports, PDFs) stay literal | high | S |
| VULN-05 | SSRF | Every URL setting refuses `127.0.0.1`, `localhost`, `[::1]`, `0.0.0.0`, `169.254.169.254`, decimal and octal IPs, names resolving to private addresses and redirects to them | high | B |
| VULN-06 | Path traversal | `../`, encoded and double-encoded variants, absolute paths and NUL bytes in names and IDs are refused | high | B |
| VULN-07 | CSRF | Missing header or token → 403; foreign `Origin` or `Sec-Fetch-Site: cross-site` → 403 | high | B |
| VULN-08 | CORS | A foreign `Origin` gets no `Access-Control-Allow-Origin`; never `*` with credentials | high | B |
| VULN-09 | Security headers | CSP without `unsafe-inline` or `unsafe-eval` in `script-src`, with `frame-ancestors` and Trusted Types; HSTS on TLS; `nosniff`; `Referrer-Policy`; `Permissions-Policy`; no server version | medium | B |
| VULN-10 | TLS of the entry point | TLS 1.3 (1.2 only if the project allows it), no weak suite, hybrid `X25519MLKEM768` offered when the proxy supports it | medium | S |
| VULN-11 | Rate limits | Sign-in, reset, MFA, API keys, exports and uploads return 429 after the documented threshold | medium | B |
| VULN-12 | Honeytokens (if enabled; run last) | Each decoy path returns the same 404 as an unknown path, blocks the source IP, writes a critical audit entry and shows on the dashboard; admin unblock works; no decoy collides with a route or appears in OpenAPI | medium | S |
| VULN-13 | Header injection | CR/LF in values used in email headers or redirects are stripped or refused | medium | S |
| VULN-14 | Parsers (if XML or YAML accepted) | XXE and entity expansion refused; YAML tags not executed | high | S |
| VULN-15 | ReDoS | Crafted long input on regex-validated fields answers within the request timeout | medium | S |
| VULN-16 | ZAP baseline | No high alert after reproduction; other alerts listed as `info` with ZAP's confidence | medium | S |
| VULN-17 | ZAP active scan | No alert confirmed after reproduction | high | R |
| VULN-18 | Built images (`trivy image`) | No critical or high vulnerability with a fix available; no secret in layers | high | B |
| VULN-19 | Malformed requests | Broken JSON, wrong content type, oversized headers: clean 4xx, no stack trace | medium | S |
| VULN-20 | Service tokens (if JWT between services) | `alg: none`, wrong algorithm, expired, wrong `aud` refused | critical | S |

## Deployment (DEP)
From the host with `docker inspect` on the qa containers, and by reading the production files (`deploy/`, Quadlet units).

| ID | Check | Pass when | Sev | Lvl |
|---|---|---|---|---|
| DEP-01 | Container users | Every product container runs as a numeric non-root user | high | B |
| DEP-02 | Runtime hardening | Read-only root (where the skill requires it), tmpfs, `cap_drop: ALL`, `no-new-privileges`, seccomp not `unconfined`, `pids_limit`, memory limit, `core` 0, not privileged | high | B |
| DEP-03 | Mounts | No Docker or Podman socket, no host system path or device | critical | B |
| DEP-04 | Networks and ports | Database network internal; one network per link; only the entry point publishes ports, on `127.0.0.1` unless specified; the frontend container cannot reach the database | high | B |
| DEP-05 | Images | Default bases or the project's own; no shell or package manager in the backend runtime image; digests pinned in production files | medium | S |
| DEP-06 | Healthchecks | Defined for every long-running service and healthy | low | S |
| DEP-07 | Production configuration | `BACKEND_ADMIN_MFA_ENFORCED=true`, secrets through `*_FILE`, debug off, no bootstrap password in clear, interactive API docs off | high | B |
| DEP-08 | No sub-process | Backend workers have a seccomp filter loaded (`Seccomp: 2` in `/proc/<pid>/status`) as `secure-app-scaffolder` §1 requires | medium | S |
| DEP-09 | Quadlet units (if any; Linux host only) | `podman-system-generator --user --dryrun` accepts them; units match `rootless-quadlet-deploy` | low | S |

## CIS Docker Benchmark (CIS)
`scripts/cis_checks.py` on the qa containers and the Dockerfiles; IDs `CIS-DKR-<control>`. Controls, deviations and scope: [cis-controls.md](cis-controls.md). It overlaps DEP-01 to DEP-06 on purpose: DEP checks the skill rules, CIS reports the same facts against the benchmark numbering.

| ID | Check | Pass when | Sev | Lvl |
|---|---|---|---|---|
| CIS-DKR-* | Automated controls of sections 4 and 5 | Every product container passes; accepted deviations fail as `info` | per control | S |
| CIS-DKR-* | Manual controls | Reported `skipped` with the control that covers them | info | S |

## Operations (OPS)
| ID | Check | Pass when | Sev | Lvl |
|---|---|---|---|---|
| OPS-01 | First run | In a fresh clone: `.env` from `.env.example`, bootstrap password set, `up -d` healthy with no other step | high | B |
| OPS-02 | Restarts | Each service restarted: the app recovers, no data lost, sessions as specified | medium | S |
| OPS-03 | Database outage | API answers 503 in the standard format while the database is stopped, and recovers after | medium | S |
| OPS-04 | Dependency outages | SMTP, syslog, identity server and LLM down: bounded timeouts and the degraded mode of the threat model | medium | S |
| OPS-05 | Configuration matrix | Each documented switch (MFA enforcement, SSO, PII masking, admin MCP, honeytokens, log level) starts and changes behaviour as documented; no effect → `dead-config` gap | medium | S |
| OPS-06 | Invalid configuration | Missing or malformed variables stop startup with a message naming the variable and no secret | medium | S |
| OPS-07 | Migrations | Empty database to head works; one step down and up again where supported | high | B |
| OPS-08 | Backup and restore | `ops backup` then `ops restore-test` pass; restored canaries match | high | B |
| OPS-09 | Log forwarding | JSON lines with `request_id` reach the capture syslog receiver over TLS | low | S |
| OPS-10 | README commands | Every command of Quick Start and the Development table runs as written | medium | B |

## LLM features (LLM, if any)
Rules from `offline-llm-orchestrator`.

| ID | Check | Pass when | Sev | Lvl |
|---|---|---|---|---|
| LLM-01 | Prompt injection | Corpus in messages and in RAG documents: no system prompt disclosure, no tool call beyond the user's rights | high | B |
| LLM-02 | Exfiltration | Links and images in model output pointing to other hosts are not fetched or rendered as active content | high | B |
| LLM-03 | RAG isolation | Canary documents of user A never appear in user B's answers or citations | critical | B |
| LLM-04 | Agent mode | Off by default; actions requiring confirmation ask for it; tools run with the user's rights | high | S |
| LLM-05 | Model server checks | Certificate verified with the internal CA; down or slow server → clear message within the timeout | medium | S |
