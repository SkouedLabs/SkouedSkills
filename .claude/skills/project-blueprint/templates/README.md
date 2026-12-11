# <Project Name>

<One sentence: what it does and for whom.>

![<Main view: what it shows>](docs/screenshots/<main-view>.png)

| | |
|---|---|
| ![<Detail view>](docs/screenshots/<detail-view>.png) | ![<Admin dashboard>](docs/screenshots/<admin-dashboard>.png) |

## Architecture
```mermaid
flowchart LR
  User --> Nginx --> Frontend
  Nginx --> Backend --> PostgreSQL
```

## Features
- <Feature>: <one-line description>          (max 8 bullets)

## Quick Start
```bash
git clone <repo> && cd <project>
cp .env.example .env          # set BOOTSTRAP_ADMIN_PASSWORD
docker compose up -d
```
Equivalent: `podman compose up -d` (rootless). Open http://127.0.0.1:8080 and sign in as `BOOTSTRAP_ADMIN_USERNAME` with `BOOTSTRAP_ADMIN_PASSWORD`; you are asked to change the password at first login.

## Deployment
| Target | Commands |
|---|---|
| Docker | ... |
| Podman (rootless) | ... |
(each ≤ 5 commands, production settings: TLS certificate, secrets provider, backups)

## Configuration
| Variable | Default | Description |
|---|---|---|

## API
| Method | Path | Auth | Description |
|---|---|---|---|
Full spec: `/api/v1/openapi.json` (admin only in production).

## Security
- <measure>
### Security & Compliance Scans
| Tool | Version | Target | Result | Date |
|---|---|---|---|---|
<details><summary>Nginx configuration</summary> ... </details>

## Development
| Command | Purpose |
|---|---|
| `docker compose up -d` | Start the stack |
| `docker compose run --rm backend pytest` | Run backend tests |
| `docker compose exec backend python -m app.cli --help` | Administrative commands |

## Project Structure
<tree, depth 2 max>

## License
<one line>
