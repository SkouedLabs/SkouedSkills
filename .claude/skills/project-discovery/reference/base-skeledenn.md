# Starting Base: Skeledenn

The base is a runnable, secure-by-design web application: sign-in, roles, admin console, LLM assistant and MCP endpoint, with the security baseline already wired.

- **Repository:** https://github.com/SkouedLabs/Skeledenn (branch `main`, no tags)
- **Version:** the generator takes the base's default branch at creation time, because the base keeps evolving. The commit actually used is printed by the generator and recorded in the decisions log of `docs/progress.md`, so each project knows which base version it started from. Pass `--ref <branch|tag|commit>` to start from a fixed version instead.
- **Generator:** `scripts/create_from_base.py <target-dir> --name "<Name>" [--ref <ref>]`. It needs git and network access.
- **Review before adopting a new base version:** the base changes do not reach existing projects automatically. Compare the base's new commits against `reference/base-skeledenn.md` when reviewing the base.

## When to propose it
Propose the base for a new project that needs a web application with user accounts, roles or an admin area. Do not propose it for:
- a static site or a service with no users (use `secure-app-scaffolder` directly);
- data of level 3 or higher without the homologation review (see `secure-app-scaffolder/reference/anssi-baseline.md`), since the base does not yet cover those requirements (see "Not in the base").

## Measures applied by the base
Each line names the skill that owns the measure. Describe these to the user in plain words when proposing the base; do not paste this table.

| Area | Measure in the base | Owned by |
|---|---|---|
| Sign-in | Local accounts with Argon2id and a NIST-style password policy with a common-password list | `secure-app-scaffolder` §8 |
| Sign-in | LDAPS with verified TLS; OIDC code flow with PKCE, state and nonce | `secure-app-scaffolder` §8 |
| MFA | TOTP with replay protection; enforced for administrators (`BACKEND_ADMIN_MFA_ENFORCED`, default `true`) | `secure-app-scaffolder` §8 |
| Sessions | Server-side sessions in `__Host-` cookies | `secure-app-scaffolder` §8 |
| Authorization | Deny-by-default: every route declares a permission, and the app refuses to start otherwise | `secure-app-scaffolder` §5 |
| Data | AES-256-GCM per-column encryption with keys derived per purpose from one master key | `secure-app-scaffolder` §4 |
| Secrets | Generated at first start, mounted per container through volume sub-paths | `secure-app-scaffolder` §1, §4 |
| Database | Superuser, owner role for migrations and DML-only runtime role, each with its own password | `secure-app-scaffolder` §4 |
| Audit | HMAC hash-chain audit log, append-only for the runtime role, chain verification in the admin console | `secure-app-scaffolder` §7 |
| Web | CSRF defence (`X-Requested-With` header and Origin allowlist); `Idempotency-Key` on creating requests | `secure-app-scaffolder` §3, §4 |
| Web | nginx adds HSTS, CSP with Trusted Types and rate limits | `secure-app-scaffolder` §3 |
| Outbound | OIDC and LLM calls checked against SSRF; TLS always verified; private CA supported | `secure-app-scaffolder` §4 |
| Containers | Rootless, read-only, no Linux capabilities, `no-new-privileges`, PID limit; no shell in the backend image | `secure-app-scaffolder` §1 |
| Supply chain | `npm audit` and `pip-audit` (high and above) fail the image build | `secure-app-scaffolder` §2 |
| AI | Agent mode off by default; tools run with the caller's permissions; tool results wrapped as untrusted data | `offline-llm-orchestrator` §6, §7.1 |
| MCP | Scoped API keys (`mcp:use`, `mcp:admin`); admin MCP endpoint off by default | `secure-app-scaffolder` §9 |

## Look and identity
The base ships its own look: colour values in `frontend/src/styles/tokens.css` (light and dark), a light, dark or system switch in the top bar, and the logo mark `frontend/public/logo-mark.png`, used in the top bar, on the login page and as favicon. `logo-full.png` and `logo-full-dark.png` show the template's name in the image and no code uses them. The generator copies them unchanged; the project replaces them when the user provides a full logo (`project-discovery` §9). Batch J asks whether to keep this look and proposes the user's own logo.

## Not in the base (decide or add)
- **MFA for every user:** the base enforces it for administrators only. Data of sensitivity level 3 requires it for all users in production (`secure-app-scaffolder` §8).
- **Honeytokens:** absent.
- **Image signing and digest pinning:** the compose file says to pin images by digest before production; this is not done.
- **Trivy and OpenSCAP scans:** listed as "not run yet" in the base README, so there is no evidence yet.
- **Offline backups, restore test and continuity file (`docs/security/continuity.md`):** absent. The README says to back up the database and secrets volumes together.
- **TLS certificate:** the base generates a self-signed certificate. Production needs a real certificate, either in the base or in a reverse proxy (`reverse-proxy-hardening`).
- **Homologation dossier:** absent.

## Proposal to the user
Present the proposal in the user's language, then ask. Keep it short:

1. One sentence: the base is a working, hardened web application they can start from instead of an empty project.
2. The applied measures, grouped as: sign-in and MFA, authorization and audit, data and containers, web and supply chain, AI and MCP. Two or three lines each, in plain words. Then the look: the base's colours and logo, and whether to keep them.
3. The gaps from "Not in the base", especially MFA for all users if the data is sensitive.
4. The choice, with `AskUserQuestion`:
   - **Start from Skeledenn (recommended):** the generator clones the base's current version and renames it.
   - **Start from an empty project:** the usual `project-blueprint` skeleton, and every measure is decided in batch G.
   - **Adapt:** the user names what to change, for example another commit or a different stack.

The base is a template, not a finished product. Its measures are not decided until the user says so. After the user accepts the base, ask which measures to implement by default for this project, with `AskUserQuestion` (one question per area, at most four per call):

- **Area questions** (sign-in and MFA; authorization and audit; data and containers; web and supply chain; AI and MCP). Options: keep the base's measures as they are (recommended); keep them but change some (the user names which); drop the area's measures, with a reason.
- **Gap questions** (the list above). Options: implement for this project; not for this project (with a reason); decide later (with the milestone).

Record each answer as `applied (Skeledenn)`, `not applied` with the user's reason, or `deferred` with the milestone. Do not default any measure silently in either direction.
