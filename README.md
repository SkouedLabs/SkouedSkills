<p align="center">
  <img src="docs/logo.png" alt="Skoued Skills logo" width="160">
</p>

# Secure App & Offline AI Skills

Claude Code skills that make the assistant produce secure-by-design (ANSSI/CIS/FBI/OWASP ASVS), offline-first and consistently structured applications, in English by default.

## Content
| Path | Purpose |
|---|---|
| `CLAUDE.md` | Global rules: skill routing, English by default, no change-log comments, precedence, git limits. |
| `.claude/skills/secure-app-scaffolder/` | Hardened rootless stack, authorization, uploads, encryption, auth (OIDC/LDAPS/WebAuthn), tamper-evident audit, supply chain (SBOM, cosign, Trivy, OpenSCAP), MCP endpoints. `reference/` holds compose, Nginx and security-test templates. |
| `.claude/skills/offline-llm-orchestrator/` | Ollama / OpenAI-compatible connectors, model integrity, internal CA, RAG isolation, prompt-injection and exfiltration defenses, opt-in agent mode, MCP. |
| `.claude/skills/reverse-proxy-hardening/` | Host-installed Nginx reverse proxy and Fail2ban on Debian/Ubuntu and AlmaLinux: live CVE gate, TLS with hybrid PQ, rate limiting, probe filtering, admin IP allowlists, jails, ModSecurity + CRS WAF, nftables threat-feed blocklist, systemd sandbox, SELinux. `reference/` holds ready-to-adapt configuration files and install/verification guides. |
| `.claude/skills/rootless-quadlet-deploy/` | Production deployment with rootless Podman Quadlet: one non-login service account per app, non-root container processes on subordinate UIDs, pods, hardened read-only containers, ports on 127.0.0.1 reachable by the reverse proxy only (nftables owner match), signed digest-pinned images, secrets, backups, operations and verification. |
| `.claude/skills/deep-cleanup/` | Inventory-first pre-production cleanup: debug code, AI change-log comments, mock data, secrets (tree, history, image layers), PII, metadata, IPs. |
| `.claude/skills/project-blueprint/` | Default stack (Python 3.14, Node.js 26, PostgreSQL 18), canonical layout, container-first commands, code conventions, README template (`templates/README.md`), new-project generator (`scripts/new_project.py`, skeleton in `templates/new-project/`), standard frontend shell and daily-use UX. |
| `.claude/skills/project-discovery/` | Interview of the user in batches, mapped to the capabilities of the other skills; generates `docs/specification.md`, `docs/progress.md` (resume point) and the project `CLAUDE.md`; asks everything for a new project, only the gaps for an existing one. Proposes the [Skeledenn](https://github.com/SkouedLabs/Skeledenn) base (`reference/base-skeledenn.md`: applied measures and gaps) and installs it with `scripts/create_from_base.py`. Exposed as the `/new-project` command. |
| `.claude/skills/project-qualification/` | Qualification engineer: end-to-end API and UI checks (overflow, viewports, themes), authentication against throwaway OIDC and LDAPS servers, authorization matrix, encryption at rest, XSS/SQLi/SSRF suites, dependency and image scans, CIS Docker Benchmark subset (sections 4 and 5, deviations reported rather than forced), gap search (missing, stubbed, claimed but broken). Writes a self-contained HTML report under `qualification/reports/` (gitignored) and a task list. `reference/` holds the check catalogue, CIS control map, compose overlays, runner image and results schema; `scripts/build_report.py` builds the report and `scripts/cis_checks.py` runs the CIS checks. |
| `.claude/skills/enterprise-mirror-adapter/` | Adapts a project to company mirrors: inventories base images, OS and language packages, downloads and public hosts; rewrites the build into a profile (`enterprise.env`) plus a compose overlay (in place or as forks); offers other base OS per service (AlmaLinux, UBI, Debian) and a PostgreSQL rebuild on UBI/Alma; checks that nothing still reaches the public Internet. |
| `.claude/commands/new-project.md` | Slash command `/new-project` that starts `project-discovery`. |
| `.claude/commands/qualify-project.md` | Slash command `/qualify-project` that starts `project-qualification`. |
| `.claude/commands/rework-project.md` | Slash command `/rework-project`: inspects an existing project, builds a prioritized work list from the known issues and the latest qualification report, then fixes item by item. |
| `.claude/commands/adapt-enterprise.md` | Slash command `/adapt-enterprise` that starts `enterprise-mirror-adapter`. |
| `examples/wiki/` | Complete kickoff example: functional specification and phase-by-phase prompts for a secure wiki. |

## New project
### From an empty folder
1. Create an empty folder and copy only the `.claude/` folder of this repository into it. From that folder, in Git Bash, Linux or macOS:
   ```bash
   git clone --depth 1 --filter=blob:none --sparse https://github.com/SkouedLabs/SkouedSkills.git skills-src
   git -C skills-src sparse-checkout set .claude
   cp -r skills-src/.claude .
   rm -rf skills-src
   ```
   In PowerShell:
   ```powershell
   git clone --depth 1 --filter=blob:none --sparse https://github.com/SkouedLabs/SkouedSkills.git skills-src
   git -C skills-src sparse-checkout set .claude
   Copy-Item -Recurse skills-src\.claude .
   Remove-Item -Recurse -Force skills-src
   ```
   If you already have a copy of the repository, copy its `.claude/` folder instead. Requirements: Claude Code, Python 3, git with access to GitHub, and Docker or rootless Podman to run the result.
2. Open the folder in Claude Code and run `/new-project <short idea>`. If the command is not listed, say "I want to start a new secure web app: <idea>" and `project-discovery` triggers on its own.
3. Claude asks questions in batches: purpose, users and roles, features, data and its sensitivity, integrations, deployment, stack, and the look (theme, accent colour, dark mode, and your own logo; the default logo stays in place until you provide one). For an app with user accounts it proposes the [Skeledenn](https://github.com/SkouedLabs/Skeledenn) base, explains the measures it already applies and the ones it lacks, then asks which of them to keep, change, drop or add. Each measure ends up recorded as applied, not applied (with your reason) or deferred (with a milestone). Answer "I don't know" freely: it becomes an open question with a default.
4. After you confirm the recap, Claude installs the base into the folder (`create_from_base.py`: clones the base, renames its identifiers, starts a fresh git history without commit or remote) and writes `docs/specification.md`, `docs/progress.md` and `CLAUDE.md`. These files and `.claude/` are gitignored by default.
5. Start the stack from the project folder (details in its own README):
   ```bash
   docker compose up -d --build        # or: podman compose up -d --build
   docker compose run --rm init python -m app.cli show-initial-credentials
   ```
   Open `https://localhost:8443` (self-signed certificate) or `http://localhost:8080`, sign in as `admin` with the printed password and change it.
6. Continue in the same folder: ask Claude to implement the features in the order of `docs/progress.md`. A new session resumes from `CLAUDE.md` and `docs/progress.md`. Before going to production, ask for `deep-cleanup`.

The base is a starting point, not a decision: the measures you drop or defer are written to `CLAUDE.md`, so later sessions follow your choices and not the base's defaults. The base evolves on GitHub; the commit used is recorded in `docs/progress.md`, and changes made to the base afterwards never reach your project on their own.

### Without the base
Decline the base when it is proposed, or run the generator yourself. It writes the full structure (Dockerfiles, Compose file, `.gitignore`, `.dockerignore`, `.editorconfig`, pre-commit, `.env` with a generated database password, runnable backend and frontend skeletons, README), runs `git init -b main` and never commits. The target must be missing or empty, or hold only `.claude/`, `docs/` or `CLAUDE.md`; existing files are kept, so `.` works as the target in a folder that only holds `.claude/`.
```bash
python .claude/skills/project-blueprint/scripts/new_project.py ../my-app --name "My App"
cd ../my-app
# set BOOTSTRAP_ADMIN_PASSWORD in .env
docker compose up -d        # or: podman compose up -d
```
Administrative tasks run through the engine, for example `docker compose exec backend python -m app.cli admin create <username>`. No Makefile is required; see `project-blueprint` for the full command list.

## Qualify and rework
1. In the project folder, run `/qualify-project` (optionally with a focus such as `api ui` or `auth with SSO`). Claude confirms the plan, starts an isolated copy of the stack (`docker compose -p <slug>-qa`, no published ports, throwaway data), runs the checks, removes the copy, and writes `qualification/reports/<run>/report.html`. Open it in a browser; the folder is gitignored.
2. The report gives a verdict, findings by severity with evidence, the features and security measures that are not really implemented, and proposed tasks.
3. Run `/rework-project` to turn the report and the known issues into an ordered list (`R1`, `R2`, ...). You choose what to do now, defer or drop; Claude fixes item by item, test first, and recommends a new qualification run.

Requirements: Docker or rootless Podman (Compose 2.24 or later for the overlays) and Python 3 to build the report. Identity servers (Keycloak, an LDAP server), ZAP and the runner base image are pinned by you in `qualification/.env`; nothing is pulled at run time except what you named.

## Enterprise mirrors
Run `/adapt-enterprise` in a project that must build inside a company network. Claude asks which registries and package mirrors exist, which base OS each service should use (Alpine, Debian, AlmaLinux, UBI) and whether PostgreSQL is rebuilt on UBI/Alma, shows the diff, then writes `enterprise.env.example`, `docker-compose.enterprise.yml` and parametrized Dockerfiles. Build with `docker compose -f docker-compose.yml -f docker-compose.enterprise.yml --env-file .env --env-file enterprise.env up -d --build`. Distro repositories of AlmaLinux and UBI do not provide Python 3.14 or PostgreSQL 18; the skill lists the options.

## Usage
Copy `.claude/` into an existing project to apply the rules to it, run `/new-project` there to document it (only the gaps are asked), or use "New project" above to start from scratch. Skills also trigger automatically from their descriptions. See [examples/wiki/README.md](examples/wiki/README.md) for a full walkthrough.
