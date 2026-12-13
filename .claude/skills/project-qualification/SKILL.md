---
name: project-qualification
description: Use when the user wants to qualify, test end to end, validate or audit a project before a milestone or release, or asks what is really implemented ("qualify", "qualification", "QA", "acceptance testing", "recette", "test everything", "test report", "is it really done"). Acts as a qualification engineer against a throwaway copy of the project's own stack - functional checks traced to the specification, end-to-end API tests on seeded datasets with parameter variations, UI checks across viewports and themes (overflow, console errors, accessibility, keyboard), authentication against throwaway OIDC and LDAPS servers, authorization matrix, encryption at rest, dependency and image scans, XSS/SQLi/SSRF/path traversal payload suites, container hardening and operations. Finds what is missing or only stubbed, writes a self-contained HTML report in a git-ignored folder and turns findings into tasks for /rework-project.
---
# Project Qualification

Answers one question with evidence: does the running project do what `docs/specification.md` and `CLAUDE.md` say, and does it do it safely? Every statement in the report comes from a check that ran. A check that did not run is reported as skipped, never as passed.

This skill tests and reports; it does not fix. Findings become tasks, and `/rework-project` (`project-discovery` §10.6) applies them.

## Reference files
- [reference/test-catalogue.md](reference/test-catalogue.md): checks per layer, pass criteria and default severity.
- [reference/auth-test-env.md](reference/auth-test-env.md): throwaway OIDC and LDAPS servers, test PKI, synthetic identities and their checks.
- [reference/compose.qualification.yml](reference/compose.qualification.yml) and [reference/compose.qualification-auth.yml](reference/compose.qualification-auth.yml): compose overlays for the test runner, ZAP, the test PKI and the identity servers.
- [reference/runner.Dockerfile](reference/runner.Dockerfile): test runner image (Python, pytest, httpx, Playwright).
- [reference/overflow-check.js](reference/overflow-check.js): layout overflow detection run in each page by the UI layer.
- [reference/test-plan.md](reference/test-plan.md): template of the application-specific functional test plan.
- [reference/results-schema.md](reference/results-schema.md): the `results.json` format.
- [scripts/build_report.py](scripts/build_report.py): builds the HTML report from `results.json` (Python standard library only).
- [reference/cis-controls.md](reference/cis-controls.md) and [scripts/cis_checks.py](scripts/cis_checks.py): CIS Docker Benchmark subset (sections 4 and 5), its scope and accepted deviations.

The security test matrix of `secure-app-scaffolder` ([security-tests.md](../secure-app-scaffolder/reference/security-tests.md)) is part of the qualification: it runs as the backend's own suite (check FUN-03), and each missing row is a gap. It is not copied here.

## 1. Rules of Engagement
The authorized scope is the user's own project, run on this machine for the qualification.
- **Targets:** only the stack started for the run, reached by its compose service names. Never production, a shared environment or a third-party host. A remote test environment is allowed only if the user names it and owns it; it is then recorded in the report scope. Every tool gets its target explicitly, and scanners are restricted to it.
- **Isolation:** a separate compose project (`-p <slug>-qa`) with its own volumes and internal networks, so the developer's data is untouched and the qa containers have no Internet access. Removed with `down -v` at the end.
- **Throwaway data:** synthetic datasets only (`example.com`, generic names, RFC 5737 addresses). Passwords and keys are generated for the run into `qualification/.env` (ignored by the `.env*` rule). Never production data or secrets, never the developer's `.env`.
- **Load:** only the requests a check needs; a rate-limit check sends the threshold plus a few. No load or denial-of-service test unless the user asks, and then only on the qa stack.
- **Intrusive tools** (ZAP active scan, sqlmap) only when the user chose the intrusive level, only against the qa stack, sqlmap with `--risk` 2 at most.
- **Never weaken a measure to make a check run:** no `verify=False` in the product, no CSRF, MFA or SSRF guard switched off. Trust the test CA, allowlist the test hosts through the app's own setting, or mark the check `blocked` with the reason.
- **Read-only on product code:** write only under `qualification/`, plus `.gitignore` and `.dockerignore` entries (§2 step 3) and, after confirmation, `docs/progress.md`.
- **No secret in the report:** mask tokens, cookies and keys in evidence (first 4 characters, then `…`). Screenshots show synthetic data only.

## 2. Procedure
1. **Read** `CLAUDE.md`, `docs/specification.md`, `docs/progress.md`, `README.md`, the compose files, `.env.example`, the OpenAPI document or route table, the frontend routes, and the existing tests and CI. Without a specification, propose `/rework-project` first (it writes one), or qualify against the README and the code and say in the report that traceability is weak.
2. **Plan.** Build the functional test plan first (§2a). Keep the layers that apply (§3): no frontend means no UI layer; no AI feature means no LLM layer. Depth follows the specification: ASVS L1 runs the checks marked baseline in the catalogue; L2 (default) runs the full catalogue; L3 or sensitivity level 3 adds the intrusive level and the zero-trust checks. Confirm with one `AskUserQuestion` call:
   - layers (multi-select, every applicable layer selected by default);
   - identity servers: OIDC and LDAPS, OIDC only, LDAPS only, or none (default: what the specification uses);
   - intrusion level: payload suites and ZAP baseline (default), or also ZAP active scan and sqlmap on the qa stack;
   - UI matrix: 5 viewports in light and dark (default), or 320 px and 1440 px only.
3. **Prepare the harness** in `qualification/` (§5), reusing what exists. Adapt the reference overlays to the project's service names, build targets and variables. Choose tool images per `secure-app-scaffolder` §2 (dependency selection) and pin them by digest after the first pull. Check that reports cannot be committed: `git check-ignore -q qualification/reports/probe` must succeed. If not, add `qualification/reports/` to `.gitignore` and `qualification` to `.dockerignore` (the generated skeleton has both; the Skeledenn base and older projects may not).
4. **Static layer** (no stack needed): dependency audits, SAST, secret scan of tree and history, Dockerfile and compose checks, and the implementation-gap search (§4).
5. **Start the qa stack** from the production build targets (the images that ship), with the qa environment file:
   ```
   docker compose -p <slug>-qa -f docker-compose.yml -f qualification/compose.qualification.yml \
     [-f qualification/compose.qualification-auth.yml] --env-file qualification/.env up -d --build --wait
   ```
   `podman compose` takes the same arguments. Set `QA_RUN_ID` (`YYYYMMDD-HHMMSS`) in the shell first. Seed the datasets through the API, not straight into the database, so seeding goes through the same code as real users.
6. **Run the layers** in catalogue order with `docker compose -p <slug>-qa ... run --rm qa-runner pytest tests/<layer> --junitxml=reports/<run>/junit-<layer>.xml`. Record every check with its status and evidence as it runs. A check that cannot run is `skipped` or `blocked`, with the reason. The CIS checks run from the host while the stack is up (`scripts/cis_checks.py`, command in [cis-controls.md](reference/cis-controls.md)); their output becomes the `cis` category.
7. **Write** `qualification/reports/<run>/results.json` ([results-schema.md](reference/results-schema.md)), with screenshots and tool outputs under `artifacts/`.
8. **Build the report:** `python .claude/skills/project-qualification/scripts/build_report.py qualification/reports/<run>/results.json` writes `report.html` beside it. Without a host Python: `docker run --rm -v "${PWD}:/work" -w /work python:3.14-slim python .claude/skills/project-qualification/scripts/build_report.py qualification/reports/<run>/results.json`.
9. **Tear down:** `docker compose -p <slug>-qa <same -f and --env-file options> down -v --remove-orphans`, then check that `docker ps -a --filter label=com.docker.compose.project=<slug>-qa` lists nothing. Keep the report folder.
10. **Present** the verdict, the counts, the critical and high findings, the implementation gaps and the proposed tasks, with the report path. Ask whether to record the tasks in `docs/progress.md` (§6) and whether to start `/rework-project`.

### 2a. Functional test plan (application-specific)
The security layers test how the application resists attacks. The functional plan tests what the application is for. It is written to `qualification/test-plan.md` from the project's own documents, following [reference/test-plan.md](reference/test-plan.md), then shown to the user with the layer plan in step 2.
1. **One entry per acceptance criterion** of every feature in `docs/specification.md`, with its feature ID and a test ID (`FUN-<feature>-<n>`). A criterion without a test is reported as `not tested`, never as covered.
2. **Operations × roles:** every operation the specification or the API exposes, run for each role it names, plus one role it does not name (expected refusal).
3. **Data variations per input:** the boundaries of each validated field (empty, minimum, maximum, one over the maximum, wrong type, Unicode, long text); for forms with several fields, pairwise combinations, not the full product.
4. **State transitions:** every status or lifecycle the specification defines (created, edited, archived, deleted, and the forbidden transitions between them).
5. **Error paths:** each documented error, each dependency down (§3, Operations), concurrent edits of the same object.
6. **User journeys (UI):** each standard page type of the project's blueprint (list, detail, form, dashboard, settings) driven end to end on seeded data, with the result checked in the API and in the database, not only on screen.
7. **Pagination, sorting, filtering, export:** each combination the UI offers, on a dataset larger than one page.

"All possible tests" means every item above, to the depth the specification and the intrusion level allow. It does not mean the full cartesian product of inputs, which no run can finish; the plan states what was left out and why. The plan is part of the report: each check carries its feature ID and criterion ID, and the report shows, per feature, how many criteria were tested, passed and not tested.

A later run gets a new folder. Compare its `results.json` with the previous one and list the checks that changed status (fixed, regressed, newly tested).

## 3. Layers
| Layer | Covers | Main tools |
|---|---|---|
| Static | Dependencies, SAST, secrets in tree and history, Dockerfiles and compose, gap search | pip-audit, npm audit, Trivy, semgrep or bandit, gitleaks |
| Functional | The functional plan (§2a): every acceptance criterion, operations × roles, data variations, state transitions, error paths, journeys; plus the project's existing suites | pytest, vitest, Playwright |
| API | Every operation end to end on seeded data per role, parameter variations, error format, schema conformance | pytest + httpx, Schemathesis |
| UI | Routes × viewports × themes: overflow, console errors, failed requests, accessibility, keyboard, long content, screenshots | Playwright, axe-core, `overflow-check.js` |
| Authentication | Local sign-in, MFA (TOTP, WebAuthn), sessions, reset, bootstrap admin; OIDC and LDAPS against throwaway servers | Playwright, httpx, Keycloak, LDAP server |
| Authorization | Operation × role matrix, object-level access, mass assignment, admin functions, MCP | pytest + httpx |
| Data | Encryption at rest with canaries, password hashes, blind index, database TLS and roles, audit chain, logs and backups | psql inside the db container, app CLI |
| Vulnerabilities | XSS, SQLi, SSTI, SSRF, path traversal, open redirect, CSRF and CORS, uploads, headers, TLS, rate limits, honeytokens | Payload suites, ZAP, sqlmap (intrusive), Trivy image |
| Deployment | Container user, read-only root, capabilities, mounts, ports, networks, image pinning, production settings | `docker inspect`, compose and Quadlet files |
| CIS | CIS Docker Benchmark sections 4 and 5 on the product containers; manual controls listed; deviations reported, never forced | `cis_checks.py` |
| Operations | First run, restarts, dependency outages, configuration matrix, invalid configuration, migrations, backup and restore, logs | Compose, app CLI |
| LLM (if any) | Prompt injection, exfiltration, RAG isolation, agent action classes (`offline-llm-orchestrator`) | Payload corpus |

## 4. What "Not Really Implemented" Means
Each gap carries evidence (file and line, or check ID) and becomes a task.

| Kind | Found by |
|---|---|
| `missing` | A feature or acceptance criterion of the specification with no route, page, command or test. |
| `stub` | Code that answers without doing the work: `NotImplementedError`, `pass`, `TODO`/`FIXME` on the path, status 501, a fixed or mock response, a hardcoded list, a button or menu entry with no handler or no API call, a form that never submits. |
| `claimed` | A feature marked done in `docs/progress.md` whose checks fail or never ran. |
| `contradicted` | A measure recorded as applied in the specification or `CLAUDE.md` that a check disproves (encryption declared, plaintext in the database). |
| `dead-config` | A setting accepted from the environment or the Admin UI that has no effect (syslog configured, nothing sent; webhook saved, never called). |
| `undocumented` | A variable read by the code but missing from `.env.example` or the README table; a route missing from the OpenAPI document. |

The static search finds candidates; a check against the running stack confirms them. An unconfirmed candidate is reported with `confidence: suspected`.

## 5. Harness Layout (in the project)
```
qualification/
├── compose.qualification.yml        # runner, ZAP, qa networks, production build targets
├── compose.qualification-auth.yml   # test PKI and identity servers (only when SSO is qualified)
├── .env                             # throwaway values for the qa stack (gitignored)
├── runner/                          # Dockerfile and hashed requirements of the runner image
├── datasets/                        # synthetic seeds per role, long-content and payload corpora
├── auth/                            # realm import and directory seed templates (no passwords)
├── tests/                           # api/ ui/ auth/ authz/ data/ security/ ops/, conftest.py
└── reports/                         # gitignored, one folder per run
```
- `qualification/` is an allowed top-level folder (`project-blueprint`). The harness is committed so that a run can be repeated; `reports/` never is.
- The harness is Python (pytest, httpx, Playwright for Python) and runs in the runner container, so no host tool is needed besides the container engine.
- Test names start with the check ID (`test_api_06_page_size_over_max`), so JUnit results map to the catalogue.
- The backend's and frontend's own tests stay where they are. The harness runs them; it does not duplicate them.

## 6. Results, Report and Tasks
- **Status:** `pass`, `fail`, `not_implemented`, `skipped`, `blocked`.
- **Severity:** `critical` (authentication bypass, exploitable injection, plaintext secrets, declared-encrypted data stored in clear), `high` (access to another user's objects, stored XSS, admin MFA not enforced in a production configuration, a dependency with a known exploited vulnerability), `medium` (missing header, overflow hiding an action, missing rate limit), `low` (cosmetic overflow, minor accessibility issue), `info`.
- **Verdict** (computed by the builder): `not qualified` when a critical or high check fails, a declared measure is contradicted or a feature marked done does not work; `qualified with reservations` when other checks fail or a critical or high check was skipped or blocked; `qualified` otherwise.
- **Features:** each feature of the specification gets a verified status from its checks: pass, partial, fail, not implemented or not tested. The feature also shows its coverage: acceptance criteria tested out of total.
- **Measures:** each security measure of the specification is `verified`, `contradicted` or `not_verified`, with the checks behind it.
- **Tasks:** one per root cause, not one per failing check. Type `fix` (existing behaviour broken), `rework` (works but breaks a skill rule or the layout) or `feature` (missing or stub), with severity, feature ID, source checks and a suggested change, ordered by severity.
- **Report:** one self-contained HTML file with no JavaScript and no external resource, a CSP in a meta tag, every value escaped, light and dark themes, printable; images from `artifacts/` embedded below a size cap.
- **Recording in `docs/progress.md`** (only after the user agrees): one Current state sentence with the date, the verdict and the report folder; each task in Known issues as `Q<n>` with severity, feature ID and check IDs; a feature marked done that is not implemented goes back to `in progress` once the user confirms; one decision line `Qualification run <date>: <verdict>`.

## 7. Relation to Other Skills
- Run it after features are built and before `deep-cleanup` and a release. A release with a `not qualified` verdict is reported to the user as a blocking point.
- The security skills set the expected behaviour; this skill checks it. Where the catalogue and a security skill disagree, the security skill wins and the difference is reported.
- `project-discovery` owns the specification and progress files; this skill only adds the recorded results to them.

## Gotchas
- A check that did not run is `skipped`, never `pass`. A green report built on skipped checks is a false statement.
- The honeytoken check blocks the source IP. Run it last from a dedicated container, then unblock it through the admin action, which is itself a check.
- Rate-limit and lockout checks lock the accounts they use: give them dedicated accounts.
- `__Host-` session cookies need `Secure`: when the project serves TLS (the `secure-app-scaffolder` reference does, on 8443), run the API and UI layers against the TLS port with the test CA, or the sign-in silently fails. The generated skeleton serves HTTP only: then the TLS entry point is a finding to report (`OPS`/`VULN` checks), not a reason to weaken the cookie.
- The SSRF guard rejects private addresses, and compose networks are private. Allowlist the throwaway identity servers through the app's own setting; if the app has none, the SSO checks are `blocked` and the missing setting is a finding.
- OIDC needs the same issuer URL for the backend and the browser: the browser runs inside the runner container on the qa network, never on the host.
- `--env-file qualification/.env` replaces the project's `.env`: every variable the compose file requires must be in it, with throwaway values.
- The qa stack must not publish host ports (the overlay resets them), so it can run beside the development stack and stays unreachable from the network. `ports: !reset []` needs Docker Compose 2.24 or later; with an engine that lacks it, stop the development stack first.
- The report folder is a bind mount: on Linux, set `QA_UID` and `QA_GID` to the host user's IDs, or the runner cannot write to it.
- An overflow inside an `overflow-x: auto` container (a wide table) is by design. A page-level horizontal scroll at 320 px is a failure (WCAG 2.2 reflow).
- Scanner alerts are leads, not verdicts. Reproduce a ZAP or sqlmap alert before reporting it as `fail`; otherwise report it as `info` with the tool's confidence.
- Payloads stored by the XSS and SQLi suites live only in the qa database, which `down -v` removes. Never run the suites against a database you keep.
- Run screenshots are evidence, not README screenshots: `docs/screenshots/` comes from the project's screenshots command (`project-blueprint`).
