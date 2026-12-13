---
name: project-discovery
description: Use when the user wants to start a new project, define one from scratch, bring an existing project under a specification, add features to a project that already has one, or rework it after a review or qualification report ("new project", "I want to build", "start an app", "write the specification", "document this project", "add a feature", "rework", "fix what the report found"). Interviews the user (fully for a new project; for an existing one, inspects the code first and asks only what it cannot show), maps answers to the capabilities of the other skills, and writes docs/specification.md, docs/progress.md and the project CLAUDE.md. Run it before project-blueprint or secure-app-scaffolder.
---
# Project Discovery

Turns a request into three small, linked files that let any AI session understand what the user wants and resume the work without re-asking:

| File | Holds | Changes when |
|---|---|---|
| `docs/specification.md` | What the user wants and why: users, features with acceptance criteria, data, integrations, constraints | Requirements change |
| `docs/progress.md` | Where the work stands: current state, next steps, feature status, decisions log, open questions | Every work session |
| `CLAUDE.md` | How to work in this repository: stack, commands, skills, conventions, hard limits | Stack, commands or conventions change |

This is deliberately lighter than a full method framework. No extra files beyond these three unless the user asks. Generated files are written in English (project rule), whatever language the conversation uses.

## 1. Capability Catalogue
Read this table before the first question. Questions are asked only where a capability needs a decision from the user.

| Skill | Capability offered | Decision to ask the user |
|---|---|---|
| `secure-app-scaffolder` | Hardened rootless stack, authz (RBAC, object-level), uploads, audit trail, OIDC/LDAPS/WebAuthn, admin area, MCP endpoints | Users and roles, data sensitivity, uploads, SSO, audit depth, MCP needed |
| `offline-llm-orchestrator` | Local LLM (Ollama, vLLM, llama.cpp, LocalAI), chatbot, RAG, opt-in agent mode, MCP server | Any AI feature, model source, documents to index, agent actions allowed |
| `project-blueprint` | Canonical layout, README template, frontend shell and daily-use UX, standard page types, minimal Alpine base images | Frontend needed, languages (default English), dark mode, main page types, Docker account with Docker Hardened Images (`dhi.io`) access (default: public Alpine images) |
| `enterprise-mirror-adapter` | Build from company registries and package mirrors, other base OS (AlmaLinux, UBI), PostgreSQL rebuilt on UBI/Alma, internal CA | Internal image registry and package mirrors (URLs, not credentials), mandated base OS per service, internal CA, proxy (default: public sources) |
| `reverse-proxy-hardening` | Host Nginx, Fail2ban, ModSecurity WAF, nftables blocklists, TLS | Internet-exposed or internal only, existing host to install on |
| `rootless-quadlet-deploy` | Production on Linux with rootless Podman Quadlet, nftables, signed images | Production host (Debian/Ubuntu/AlmaLinux) or Docker only for now |
| `deep-cleanup` | Pre-production cleanup: secrets, mock data, PII, metadata, history scan | Only at release time; no question now |
| `project-qualification` | Qualification run: end-to-end, UI, authentication against throwaway SSO servers, vulnerability checks, gap report | Only at a milestone or release; ask whether SSO (OIDC, LDAPS) must be qualified, so the specification names the identity sources |

Do not present this table to the user. Use it to decide which questions matter and to fill the specification's decisions.

The starting base (Skeledenn, its current version) is described in `reference/base-skeledenn.md`, with its applied measures and gaps.

## 2. Step 0: Detect the Project State
Before asking anything, inspect the target directory:
- Existing code (`backend/`, `frontend/`, `src/`, `package.json`, `pyproject.toml`, `Dockerfile`), git history, `README.md`, `docs/`, an existing `CLAUDE.md`.
- A folder that holds only `.claude/` (the skills), `docs/` or a `CLAUDE.md` copied from the skills repository has no project code: it is a new project, and the target directory is that folder itself (`.`).

Then choose the mode:

- **New project (no code yet):** full interview. Questions at the start are cheap; rework after coding is not. Ask generously in batches (section 3), until every decision that changes the design is answered or recorded as an open question.
- **Existing project (code present):** inspect the code and docs first, then ask only about gaps, contradictions and decisions the code cannot show, as set out in §10. Record what the code shows as `inferred, to confirm`. Never ask what the code already answers.

**Starting base (new projects with user accounts):** before the batches, propose the Skeledenn base, following `reference/base-skeledenn.md`. Explain its applied measures and gaps in plain words, then ask the user to start from it, start empty, or adapt. If the user accepts, ask which of the base's measures to implement by default and which gaps to fill, as described in the reference; batch G then records those answers. Once the recap is confirmed (§3 step 5), the project is created with `scripts/create_from_base.py` before the three files are written into it. If the user declines, continue with the batches as usual.

## 3. Interview Procedure (new project, and the gap questions of §10)
1. **Start from what is known.** Read the request and any existing files. Do not ask what is already answered.
2. **Ask in batches** with `AskUserQuestion` (at most 4 questions per call, 2–4 options each, plus free text). Batches in this order, skipping those that do not apply:
   - **A. Purpose:** what the project does, for whom, the problem it solves, what "success" looks like.
   - **B. Users and roles:** who signs in, roles (admin, editor, viewer…), public pages, expected user count.
   - **C. Features:** the 5–8 core features, what is explicitly out of scope, what "first version done" means.
   - **D. Data:** kinds of data, personal data (PII), retention, uploads (types and sizes), exports, backups, audit trail. Also the **sensitivity level** (1 not sensitive, 2 significant, 3 grave, 4 critical or classified; aggregating data can raise it) and any regulatory regime (health, finance, public sector). Level 4 is out of scope of these skills: stop and tell the user. Ask the **homologation** need, and for level 3 or an exposed service, the criticality and exposure that set the level (`secure-app-scaffolder/reference/anssi-baseline.md`). Ask who restores service after an incident: offline backup, restore tests, continuity and crisis contacts.
   - **E. Integrations:** SSO (OIDC or LDAP), SMTP, webhooks, external APIs, AI features (local LLM, RAG, MCP, agents).
   - **F. Deployment:** target (Docker, rootless Podman, Linux host with Quadlet), exposure (internet or internal), TLS, existing reverse proxy.
   - **G. Security measures:** for each skill that applies (section 4), ask which of its measures to implement. Use the measure list below, one question per skill, in one or two `AskUserQuestion` calls. Each question offers the default as the first option.
     - `secure-app-scaffolder` (applies whenever there is a backend). Default: baseline applied (Argon2id, server-side sessions, zero-trust input validation, object-level authorization, audit log). Ask about: assurance level (ASVS L1, L2 or L3, default L2), dependency selection policy (maintained, widely used, licence-checked, pinned; AI-BOM for models), offline backups and `docs/security/continuity.md`, `SECURITY.md` and `security.txt`, SSO (OIDC or LDAPS), WebAuthn or passkeys, column-level encryption of personal data, honeytokens (decoy endpoints at scanner targets such as `/.env` or `/wp-admin`, blocking the source IP), file uploads, image signing and dual scanning (Trivy and OpenSCAP).
     - `offline-llm-orchestrator` (only if an AI feature was chosen). Ask about: fully offline or outbound calls allowed, model integrity checks, prompt-injection and exfiltration defenses (default on), agent mode (default off; if on, the action classes autonomous, approval-required and forbidden, who approves, and call limits, per `offline-llm-orchestrator` §7.1), exposing an MCP server, and for RAG the retrieval authorization source and the deletion and retention rules.
     - `rootless-quadlet-deploy` (only if production runs on Linux). Ask about: rootless Podman Quadlet or Docker Compose only, nftables rules restricting published ports, signed and digest-pinned images.
     - `reverse-proxy-hardening` (only if internet-exposed). Ask about: ModSecurity with OWASP CRS, Fail2ban, layered rate limiting, threat-feed blocklists, anti-DDoS needs (upstream filtering, degraded mode, response procedure).
     - `deep-cleanup`: no question. It is the release gate, recorded as a required step before the first production release.
     - If the starting base is accepted (§2), batch G uses the answers to the default-measures questions in `reference/base-skeledenn.md`, and asks about any gap the user has not decided yet.
     - Record each answer as one of three states: **applied**, **not applied** (with the user's reason), or **deferred** (with the milestone at which to decide). No measure is left out of the record.
   - **H. Stack:** propose the defaults (Python 3.14, Node.js 26, PostgreSQL 18, React + TypeScript + Vite) and ask only whether to change them; ask whether a frontend is needed at all.
   - **I. Administration and languages:** bootstrap admin username; languages beyond English; accessibility level (WCAG 2.2 AA is the default).
   - **J. Look and identity** (only if there is a frontend; for an existing project, read the current colours and logo first and ask only what is missing). One question per item, default first:
     - **Theme:** the neutral look of `project-blueprint` (one accent colour), or a style the user names. For the Skeledenn base: keep its theme (recommended) or change its colours.
     - **Accent colour:** keep the default, or give a hex value. Check that text reaches 4.5:1 on the light and on the dark surface (WCAG 2.2 AA); if it does not, propose the nearest shade that does and ask again.
     - **Logo:** keep the default logo for now (the base's logo; the generic skeleton has none, so a generic placeholder), or a file the user provides (recommended: give its path; PNG or SVG, square). Until a file is given, record the default as an open question in `docs/progress.md`.
     - **Dark mode:** follows the system (default), or a theme switch in the top bar (light, dark, system).
3. **Skip what is inferable.** An API-only service has no frontend questions. A personal tool has no SSO or RBAC questions. Say which areas were skipped and why, in one line.
4. **Accept "I don't know".** Record it as an open question in `docs/progress.md` with the default that will be used. Never invent a business fact.
5. **Recap and confirm.** Show a short summary (purpose, users, features, data, integrations, deployment, stack, look and identity, open questions) and ask for confirmation before writing files.

## 4. Mapping Answers to Skills
Use this mapping to set the "Skills applied" list and the security section. The batch G answers decide which measures from each applied skill are in force. A skill that does not apply is not asked about, and that is stated in the recap.

If the user declines a measure that the skill marks as required for the chosen context (for example admin MFA in production), say so explicitly in the recap. Record the deviation with its reason in both the specification and `CLAUDE.md`. Do not drop it silently: the security skills take precedence over the other skills, and conflicts are reported, not resolved by omission.

| Answer | Consequence |
|---|---|
| Any login | `secure-app-scaffolder` §8 (Argon2id, sessions, MFA for admins in production) |
| More than one role | RBAC and object-level checks (`secure-app-scaffolder` §5) |
| Personal data | Column encryption, retention periods, export and deletion (GDPR) |
| Data sensitivity level 3 | MFA for every user in production, zero-trust ABAC (`secure-app-scaffolder` §5, §8), enhanced host hardening (`rootless-quadlet-deploy` §2), offline backup and continuity file, homologation dossier |
| Data sensitivity level 4 | Out of scope: stop and tell the user |
| Agent actions | Action classes and out-of-band approval, `offline-llm-orchestrator` §7.1 |
| File uploads | `secure-app-scaffolder` §6 limits and magic-byte checks |
| Local LLM or RAG | `offline-llm-orchestrator`, RAG isolation per user, no outbound calls |
| MCP needed | `secure-app-scaffolder` §9 user and admin MCP endpoints |
| Internet exposure | `reverse-proxy-hardening` in front of the app |
| Frontend TLS not required by the user | Frontend serves both HTTP and TLS, per the `secure-app-scaffolder` reference. The reverse proxy (`reverse-proxy-hardening`) terminates TLS in production. Any choice to drop frontend TLS is an explicit deviation, recorded in the specification and `CLAUDE.md` |
| Production on Linux | `rootless-quadlet-deploy` instead of plain Compose |
| Frontend | `project-blueprint` §3 shell and page types; the look answers of batch J set the colour tokens and the logo (§9) |
| Starting base accepted | Skeledenn at its current version, commit recorded (`reference/base-skeledenn.md`); its measures are `applied (Skeledenn)`, and the gaps are asked |

## 5. `docs/specification.md`
Lean: aim for 2–4 pages. Describe what and why, not how. Every section is present; write "None" rather than omit a section that was asked about.

1. **Purpose:** problem, users, success criteria (3 bullets max).
2. **Users and roles:** table role → permissions in plain words.
3. **Features:** one entry per feature with a stable ID (`F1`, `F2`…), a user story, and acceptance criteria as checkable statements. IDs are what `docs/progress.md` tracks.
4. **Data:** entities (plain names), personal data flagged, sensitivity level (1–3) and homologation level, retention per type, uploads, exports.
5. **Integrations:** each external system, direction, authentication method, offline constraints.
6. **Non-functional:** languages, browsers, accessibility level, availability, offline requirement. With a frontend, add the look: theme, accent colour (hex), dark mode and logo source (the user's file, or the default logo until one is provided).
7. **Security measures:** one line per measure from batch G, each marked applied, not applied (with reason) or deferred (with milestone). Name the skill that provides it.
8. **Deployment and administration:** engine, exposure, TLS, backups, environments; bootstrap admin set in `.env`; MFA enforced in production (`BACKEND_ADMIN_MFA_ENFORCED=true`).
9. **Out of scope.**

Open questions do not go here. They live in `docs/progress.md`, so each fact has one home.

## 6. `docs/progress.md`
This is the resume point. An AI session reads it first, after `CLAUDE.md`.

1. **Current state:** two or three sentences, with the date of the last update.
2. **Next steps:** ordered, at most five items, each naming the feature ID it serves.
3. **Feature status:** table `ID | Status (planned, in progress, done, dropped) | Notes`.
4. **Decisions log:** `date | decision | reason`, one line each, append-only. A changed decision gets a new line that supersedes the old one.
5. **Open questions:** `question | default used until answered`.
6. **Known issues:** bugs and debt that are not yet features.

Keep it short. When "Done" features exceed about twenty, collapse them into one line of ranges (`F1–F12 done`).

## 7. Project `CLAUDE.md`
Short and specific to this project, and self-contained: the project is opened on its own, often from a folder that only held `.claude/`, so no other `CLAUDE.md` supplies the global rules. If the target already holds a `CLAUDE.md` with such rules, keep its content and add the sections below after it instead of replacing it. It must not contain paths of the user's machine, e-mail addresses, usernames or IPs.

1. **Project:** one sentence, then "Read `docs/specification.md` for requirements and `docs/progress.md` for current state before any work."
2. **Stack:** confirmed versions and chosen frameworks.
3. **Skills to load:** the skills applied, with the domain each covers, and the rule "before any task, load every skill whose domain matches the request; `project-blueprint` applies to every task that creates or edits code, writes a README or touches the UI".
4. **Commands:** engine commands (`docker compose ...`), never Make targets only.
5. **Conventions:** language (English), comment policy (no change-log comments), minimal diffs, naming from `project-blueprint`, precedence (security skills over `deep-cleanup` over `project-blueprint`; a conflict is reported to the user, not resolved silently).
6. **Look and identity** (frontend only): the accent colour in hex, the dark mode choice, and the logo: the file path, or `default logo, replace before release`. Colour values live only in `frontend/src/styles/tokens.css`; components use tokens, never hardcoded colours.
7. **Security measures:** the same list as the specification, in the same three states, so each session knows which measures are in force. Format each line as `- Applied: <measure> (<skill>)`, `- Not applied: <measure>, reason: <user's reason>` or `- Deferred: <measure>, decide at <milestone>`. Every skill named in the list must appear here with its applied measures.
8. **Hard limits:** never commit `.env`; never commit or push `CLAUDE.md` or `.claude/` unless the user says so; never run `git push`; run `git add` and `git commit` only when asked.

## 8. Keeping the Files Current
The files are only useful if they stay true. Apply these rules whenever work happens in the project:

- **Requirement changes** (user asks for something different): update the feature in `docs/specification.md`, add a decision line to `docs/progress.md`.
- **End of each work session or feature:** update `docs/progress.md` (state, next steps, feature status, new open questions or issues).
- **Stack, command, skill or convention changes:** update `CLAUDE.md` in the same change.
- **One home per fact:** requirements in the specification, state and decisions in progress, working rules in `CLAUDE.md`. Link between them; do not copy.
- **Edit, do not append history:** correct stale lines in place. The decisions log is the only append-only part.

## 9. Next Steps
After the recap is confirmed:
1. New project from the base (accepted in §2): run `python .claude/skills/project-discovery/scripts/create_from_base.py <target-dir> --name "<Name>"`, with `.` as target when the current folder only holds `.claude/`, `docs/` or `CLAUDE.md`. Then write the three files into the project and record the base commit printed by the generator in the decisions log of `docs/progress.md`. The generator needs git and network access to GitHub; if it fails, report the error and fall back to item 2.
2. New project without the base: propose, without running it, `python .claude/skills/project-blueprint/scripts/new_project.py <target-dir> --name "<Name>"`, then write the three files into it. The generator keeps files that already exist.
3. Existing project: keep the files where they are and follow §10. No generator and no base.
4. Apply the look and identity before the first feature (new frontend projects; in an existing project, change the look only when the user asks):
   - **Colour:** set the accent in the light and the dark block of `frontend/src/styles/tokens.css`, and check the contrast again. No other colour value goes into the code.
   - **Logo from a file:** copy it to `frontend/public/`, then use it for the favicon link in `frontend/index.html` (add the link if missing) and in the top bar. For the base, it replaces `logo-mark.png`.
   - **No logo yet, generic skeleton:** the skeleton has no logo, so add a neutral SVG placeholder to `frontend/public/` (the app's first letter on the accent colour), use it the same way, and record in `docs/progress.md` that it must be replaced before release. The base always has its default logo, which stays in place.
   - **Base full logos:** `logo-full.png` and `logo-full-dark.png` show the template's name, and no code uses them. If the user provides a full logo, replace them with it; otherwise keep them and record in `docs/progress.md` that they still show the template's name, to be replaced before release.
5. Implement features in the order of the specification's features, starting with the next steps in `docs/progress.md`, using the applied skills.

## 10. Existing Project: Inspect, Ask, Extend
Used when code is already present (§2). The same three files come out, but the facts come from the code first.

### 10.1 Inspect (read only)
Change no code, run no build, install or migration, and never print a secret value. Report a secret by file and line only. Check:
- **Stack:** manifests, lock files and container files (`package.json`, `pyproject.toml`, `requirements*.txt`, `Dockerfile`, compose files): languages, versions, frameworks, and the commands they imply.
- **Layout:** folders against `project-blueprint` (frontend, backend, deploy, docs, scripts). Note divergences; do not restructure.
- **Behaviour behind the measures:** sign-in and password hashing, sessions, MFA, authorization on each object access, input validation, uploads, audit logging, container user and published ports, environment variable names (not values), dependency pins.
- **Look (if there is a frontend):** colour tokens, logo files, theme switch.
- **Existing docs and tests:** `README.md`, `docs/`, `CLAUDE.md`, the test suite and CI configuration.
- **Git:** branch, remote, the current commit (recorded as the adoption point), and whether secret files such as `.env` are tracked.

For a large repository, search these areas rather than reading everything.

### 10.2 Map and mark
- Each finding is a claim with its evidence (file and line), marked `inferred, to confirm`.
- Classify each measure of batch G as **seen in code**, **not seen** or **unclear**. A dependency in a manifest is not evidence: look for its use.
- Gaps against the skills' rules (for example a secret in a tracked file, an object endpoint without an authorization check, a container running as root) go to the Known issues of `docs/progress.md`, with file and line. They are not fixed during adoption.

### 10.3 Ask
- One or two short batches from §3, limited to what 10.1 could not settle. Never ask what the code answers.
- Ask for confirmation rather than for a blank: state what the code shows, offer "yes, as inferred" first, then the alternatives.
- Typical gaps: purpose and users, when the README does not say; contradictions between code and docs; unfinished measures to implement or defer; sensitivity level and homologation; exposure and production target; keep the current layout, or plan a move later (recorded as a decision).

### 10.4 Write
- Keep the user's files. If `docs/specification.md` exists, keep its text and add only the missing sections. If `docs/progress.md` exists, keep its history and add what is missing. The same applies to an existing `CLAUDE.md` (§7).
- Specification: one feature per user-visible capability the code shows, with a stable ID and checkable criteria, all marked `inferred, to confirm` until the user confirms them.
- Progress: current state, next steps, feature status (`done` where the code shows it, with the note `to confirm`), Known issues, and a first decision line that records the adoption commit.
- `CLAUDE.md`: add the sections of §7 that are missing, with each measure in the state the user confirmed.

### 10.5 Add features later
The same rules as §3 and §8, limited to the feature:
1. Read `docs/specification.md`, `docs/progress.md` and `CLAUDE.md` first.
2. Ask only what the feature raises: its users and roles, its data and sensitivity, its integrations, the batch G measures it touches (an upload brings the upload limits of `secure-app-scaffolder`, an AI feature brings `offline-llm-orchestrator`), and the look if it adds a screen (batch J, only what changes).
3. Add it to the specification with the next free ID and checkable acceptance criteria. Do not renumber or rewrite existing features.
4. Add it to the feature status and next steps in `docs/progress.md`, with a decision line for what was chosen and why.
5. If the stack, commands, measures or conventions change, update `CLAUDE.md` in the same change (§8).
6. Confirm the feature entry with the user, then implement it (§9 item 5).

### 10.6 Rework
Entered through `/rework-project`: the project exists and must be corrected, not extended. Inputs are the user's own list, the Known issues of `docs/progress.md`, and the latest qualification report (`qualification/reports/<latest>/results.json`, from `project-qualification`) when present.
1. Run 10.1 to 10.4 if `docs/specification.md` or `docs/progress.md` is missing; otherwise read them and the report's `tasks` and `implementation_gaps`.
2. Build one list of work items numbered `R1`, `R2`, …, each with type (`fix`, `rework`, `feature`), severity, feature ID, source (report task, check ID, Known issue or user request) and the file or area concerned. One item per root cause, merged when several checks share it.
3. Order: security and data integrity first, then broken features, then layout and UX, then conventions. Stubs that the specification promises are `feature` items, not hidden inside fixes.
4. Ask the user once: which items to do now, which to defer, which to drop. Record every answer as a decision line. Do not edit code before this confirmation.
5. Work item by item. Write the test that shows the defect first (it fails), fix, run the project's tests through the container engine, then the item's check again. Minimal diffs: no restructuring beyond the item. A large move (layout, framework) is proposed as its own item, never mixed into a fix.
6. Update `docs/progress.md` after each item (Known issues, feature status, decisions). A feature goes to `done` only when its checks pass.
7. When the list is done or paused, recommend a new `/qualify-project` run and compare it with the previous one.

## Gotchas
- The generated `.gitignore` excludes `CLAUDE.md`, `.claude/`, `docs/specification.md` and `docs/progress.md` by default. Say so in the recap. Do not force-add them, and do not remove the exclusion, unless the user asks.
- Do not write the `CLAUDE.md` of this skills repository. The generated file belongs to the new project.
- Do not store secrets, passwords or tokens in any of the three files. Name the variable only (`BOOTSTRAP_ADMIN_PASSWORD`).
- In an existing project, never copy a secret found in the code or in a `.env` file into a file or a reply. Name the file and line, and say that a secret committed to git must be rotated.
- A question asked only because the catalogue mentions it is noise: ask only if the answer changes the design.
- The starting base's own files (`CLAUDE.md`, `docs/specification.md`, `docs/progress.md`) describe the base, not the project. The generator removes them; never restore them. Its `docs/security/threat-model.md` and `SECURITY.md` are kept, and the project must update them.
- Record the base commit the project started from in `docs/progress.md`. Base changes never reach an existing project on their own; review them before porting anything.
- The base's `logo-full.png` and `logo-full-dark.png` show the template's name in the image. The generator copies them unchanged; the project replaces them when the user provides a full logo, and otherwise records the leftover name as an open question (§9).
- Use only a logo or colours the user has the right to use. Never download a logo or a palette from the web.
- Do not document an existing project as if the user had decided it. Inferred content stays marked `inferred, to confirm` until they confirm it.
- Do not describe a security measure as in force unless the user chose it in batch G or confirmed it in the recap. A measure the user did not discuss is recorded as `deferred`, not `applied`. In an existing project, a measure the code shows is recorded as `applied (inferred, to confirm)` until the user confirms it, and a measure the code does not show is asked about, not assumed.
- Do not let `CLAUDE.md` grow into a second specification. If it needs more than a screen, the extra content belongs in the specification or progress file.
