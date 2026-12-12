---
name: project-discovery
description: Use when the user wants to start a new project, define one from scratch, or bring an existing project under a specification ("new project", "I want to build", "start an app", "write the specification", "document this project"). Interviews the user (fully for a new project, only on gaps for an existing one), maps answers to the capabilities of the other skills, and writes docs/specification.md, docs/progress.md and the project CLAUDE.md. Run it before project-blueprint or secure-app-scaffolder.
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
| `project-blueprint` | Canonical layout, README template, frontend shell and daily-use UX, standard page types | Frontend needed, languages (default English), dark mode, main page types |
| `reverse-proxy-hardening` | Host Nginx, Fail2ban, ModSecurity WAF, nftables blocklists, TLS | Internet-exposed or internal only, existing host to install on |
| `rootless-quadlet-deploy` | Production on Linux with rootless Podman Quadlet, nftables, signed images | Production host (Debian/Ubuntu/AlmaLinux) or Docker only for now |
| `deep-cleanup` | Pre-production cleanup: secrets, mock data, PII, metadata, history scan | Only at release time; no question now |

Do not present this table to the user. Use it to decide which questions matter and to fill the specification's decisions.

The starting base (Skeledenn, its current version) is described in `reference/base-skeledenn.md`, with its applied measures and gaps.

## 2. Step 0: Detect the Project State
Before asking anything, inspect the target directory:
- Existing code (`backend/`, `frontend/`, `src/`, `package.json`, `pyproject.toml`, `Dockerfile`), git history, `README.md`, `docs/`, an existing `CLAUDE.md`.
- A folder that holds only `.claude/` (the skills), `docs/` or a `CLAUDE.md` copied from the skills repository has no project code: it is a new project, and the target directory is that folder itself (`.`).

Then choose the mode:

- **New project (no code yet):** full interview. Questions at the start are cheap; rework after coding is not. Ask generously in batches (section 3), until every decision that changes the design is answered or recorded as an open question.
- **Existing project (code present):** read the code and docs first and draft the specification from them, marked `inferred, to confirm`. Ask only about gaps, contradictions and decisions the code cannot show. Usually one or two short batches. Never ask what the code already answers.

**Starting base (new projects with user accounts):** before the batches, propose the Skeledenn base, following `reference/base-skeledenn.md`. Explain its applied measures and gaps in plain words, then ask the user to start from it, start empty, or adapt. If the user accepts, ask which of the base's measures to implement by default and which gaps to fill, as described in the reference; batch G then records those answers. Once the recap is confirmed (§3 step 5), the project is created with `scripts/create_from_base.py` before the three files are written into it. If the user declines, continue with the batches as usual.

## 3. Interview Procedure (new project)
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
   - **I. Administration and languages:** bootstrap admin username; languages beyond English; dark mode; accessibility level (WCAG 2.2 AA is the default).
3. **Skip what is inferable.** An API-only service has no frontend questions. A personal tool has no SSO or RBAC questions. Say which areas were skipped and why, in one line.
4. **Accept "I don't know".** Record it as an open question in `docs/progress.md` with the default that will be used. Never invent a business fact.
5. **Recap and confirm.** Show a short summary (purpose, users, features, data, integrations, deployment, stack, open questions) and ask for confirmation before writing files.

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
| Frontend | `project-blueprint` §3 shell and page types |
| Starting base accepted | Skeledenn at its current version, commit recorded (`reference/base-skeledenn.md`); its measures are `applied (Skeledenn)`, and the gaps are asked |

## 5. `docs/specification.md`
Lean: aim for 2–4 pages. Describe what and why, not how. Every section is present; write "None" rather than omit a section that was asked about.

1. **Purpose:** problem, users, success criteria (3 bullets max).
2. **Users and roles:** table role → permissions in plain words.
3. **Features:** one entry per feature with a stable ID (`F1`, `F2`…), a user story, and acceptance criteria as checkable statements. IDs are what `docs/progress.md` tracks.
4. **Data:** entities (plain names), personal data flagged, sensitivity level (1–3) and homologation level, retention per type, uploads, exports.
5. **Integrations:** each external system, direction, authentication method, offline constraints.
6. **Non-functional:** languages, browsers, accessibility level, availability, offline requirement.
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
6. **Security measures:** the same list as the specification, in the same three states, so each session knows which measures are in force. Format each line as `- Applied: <measure> (<skill>)`, `- Not applied: <measure>, reason: <user's reason>` or `- Deferred: <measure>, decide at <milestone>`. Every skill named in the list must appear here with its applied measures.
7. **Hard limits:** never commit `.env`; never commit or push `CLAUDE.md` or `.claude/` unless the user says so; never run `git push`; run `git add` and `git commit` only when asked.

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
3. Existing project: keep the files where they are; no generator.
4. Implement features in the order of the specification's features, starting with the next steps in `docs/progress.md`, using the applied skills.

## Gotchas
- The generated `.gitignore` excludes `CLAUDE.md`, `.claude/`, `docs/specification.md` and `docs/progress.md` by default. Say so in the recap. Do not force-add them, and do not remove the exclusion, unless the user asks.
- Do not write the `CLAUDE.md` of this skills repository. The generated file belongs to the new project.
- Do not store secrets, passwords or tokens in any of the three files. Name the variable only (`BOOTSTRAP_ADMIN_PASSWORD`).
- A question asked only because the catalogue mentions it is noise: ask only if the answer changes the design.
- The starting base's own files (`CLAUDE.md`, `docs/specification.md`, `docs/progress.md`) describe the base, not the project. The generator removes them; never restore them. Its `docs/security/threat-model.md` and `SECURITY.md` are kept, and the project must update them.
- Record the base commit the project started from in `docs/progress.md`. Base changes never reach an existing project on their own; review them before porting anything.
- Do not document an existing project as if the user had decided it. Inferred content stays marked `inferred, to confirm` until they confirm it.
- Do not describe a security measure as in force unless the user chose it in batch G or confirmed it in the recap. A measure the user did not discuss is recorded as `deferred`, not `applied`.
- Do not let `CLAUDE.md` grow into a second specification. If it needs more than a screen, the extra content belongs in the specification or progress file.
