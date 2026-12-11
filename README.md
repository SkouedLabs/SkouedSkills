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
| `.claude/skills/project-discovery/` | Interview of the user in batches, mapped to the capabilities of the other skills; generates `docs/specification.md`, `docs/progress.md` (resume point) and the project `CLAUDE.md`; asks everything for a new project, only the gaps for an existing one. Exposed as the `/new-project` command. |
| `.claude/commands/new-project.md` | Slash command `/new-project` that starts `project-discovery`. |
| `examples/wiki/` | Complete kickoff example: functional specification and phase-by-phase prompts for a secure wiki. |

## New project
Two steps, in this order.

1. Define the project. In Claude Code, run `/new-project <short idea>`. Claude asks questions in batches, then writes `docs/specification.md`, `docs/progress.md` and `CLAUDE.md` in the target project after your confirmation.
2. Create the skeleton (stdlib Python only, any OS; the target must be empty or missing):
   ```bash
   python .claude/skills/project-blueprint/scripts/new_project.py ../my-app --name "My App"
   ```
   The script writes the full structure (Dockerfiles, Compose file, `.gitignore`, `.dockerignore`, `.editorconfig`, pre-commit, `.env` with a generated database password, runnable backend and frontend skeletons, README), runs `git init -b main` and never commits.

Then, in the new project:
```bash
cd ../my-app
# set BOOTSTRAP_ADMIN_PASSWORD in .env
docker compose up -d        # or: podman compose up -d
```
Administrative tasks run through the engine, for example `docker compose exec backend python -m app.cli admin create <username>`. No Makefile is required; see `project-blueprint` for the full command list.

## Usage
Copy `CLAUDE.md` and `.claude/skills/` into an existing project to apply the rules to it, or use the "New project" steps above to start from scratch. Skills also trigger automatically from their descriptions. See [examples/wiki/README.md](examples/wiki/README.md) for a full walkthrough.
