# ANSSI Baseline

Maps the ANSSI publications used by the skills to the rules that implement them. Cite a document by its short name and recommendation ID (`RAG R30`, `Docker R5`, `Linux R73`). The rules live in the skills; this file only says where.

## Documents

| Short name | Document | Version |
|---|---|---|
| Priority | Mesures cyber préventives prioritaires | 2023-05-03 |
| DevSecOps | Back to basics: DevSecOps | 1.0 |
| Zero trust | Back to basics: Zero Trust | 1.0 |
| OSS selection | Les essentiels: sélection d'un logiciel libre | 1.0 |
| Sensitive data | Les essentiels: données et traitements sensibles | 1.0 |
| DDoS | Les essentiels: dénis de service distribués | 2.0 |
| Agentic AI | Les essentiels: IA agentique | 1.0 |
| RAG | Recommandations de sécurité pour un système d'IA générative à enrichissement contextuel (ANSSI-PA-119) | 2026-10-13 |
| Docker | Recommandations de sécurité relatives aux déploiements de conteneur Docker (ANSSI-FT-082) | 2020-09-23 |
| Linux | Configuration recommendations of a GNU/Linux system (ANSSI-BP-028) | 2.0, 2022-10-03 |
| Homologation | Le guide de l'homologation de sécurité des systèmes d'information | 2025-04 |
| Start-ups | Cybersecurity guide for digital start-ups | 2025 |

## Classification inputs (decided in `project-discovery`, recorded in the threat model)

**Data sensitivity (Sensitive data).** One level per data category, judged in context:

| Level | Meaning | Consequence in the skills |
|---|---|---|
| 1 | Not sensitive | Baseline only |
| 2 | Significant impact if compromised (personal data, internal data) | Column encryption of personal data, retention, audit of access |
| 3 | Grave impact (health, financial, large personal datasets, critical business data) | Level 2 + ABAC context checks, admin access only from allowlisted networks, MFA for every user, offline backups, full risk analysis |
| 4 | Critical or classified (e.g. Diffusion Restreinte) | Out of scope of these skills: stop and tell the user that an approved product and a dedicated, accredited system are required |

Aggregation raises the level: many level-2 records can make a level-3 dataset. Each category also gets availability, integrity and confidentiality needs (low, medium, high).

**Homologation level (Homologation §3.2).** From criticality × exposure:

| Criticality \ Exposure | None | Low (controlled networks) | Significant (indirect, third parties) | Total (Internet) |
|---|---|---|---|---|
| Maximal | Intermediate | Reinforced | Reinforced | Reinforced |
| Important | Intermediate | Intermediate | Reinforced | Reinforced |
| Moderate | Simplified | Simplified | Intermediate | Intermediate |
| Minor | Simplified | Simplified | Simplified | Intermediate |

Simplified: compliance with this baseline. Intermediate: plus architecture file, operating procedures, maintenance and security-maintenance plans. Reinforced: plus a full risk analysis (EBIOS RM), resilience plan and an audit.

## Mapping

| Source | Measure | Implemented in |
|---|---|---|
| Priority | MFA, admins first, on every admin account | `secure-app-scaffolder` §8; `reverse-proxy-hardening` §5 |
| Priority | Centralised security logs of the sensitive points | `secure-app-scaffolder` §7; `rootless-quadlet-deploy` §10 |
| Priority | Offline backups, refreshed and restore-tested | `secure-app-scaffolder` §7; `rootless-quadlet-deploy` §9 |
| Priority | Inventory of critical services and provider dependencies; crisis plan with paper contacts | `secure-app-scaffolder` §0 and §7 (continuity file) |
| DevSecOps, Start-ups | Secret manager per environment, leaked-secret scans in code and logs | `secure-app-scaffolder` §1–2; `deep-cleanup` §3 |
| DevSecOps, Start-ups | Signed commits, MFA on the repository, signed artifacts, SBOM, SAST/DAST, IaC checks | `secure-app-scaffolder` §2 |
| DevSecOps, Start-ups | Production pipeline actions are admin actions; dev and prod pipelines separated; no production data in dev | `secure-app-scaffolder` §2 |
| OSS selection, Start-ups | Evaluate a dependency before adding it; watch package names (typosquatting) | `secure-app-scaffolder` §2 |
| Zero trust | Attribute-based decisions on every request, least privilege, availability of the access control | `secure-app-scaffolder` §5 |
| Start-ups | Vulnerability disclosure (`SECURITY.md`, `security.txt` RFC 9116) | `secure-app-scaffolder` §11 |
| Docker R1–R16 | Isolation, networks per link, no capabilities, limits, read-only root, engine-exported logs | `secure-app-scaffolder` §1; `rootless-quadlet-deploy` §1 and §5 |
| Linux (M/I/E/H levels) | Host hardening: minimal packages (R58), updates (R61), services (R62–R64), MAC (R37, R45–R46), sudo (R38–R44), auditd (R73), logging (R71–R72), integrity (R76), exposed services (R79–R80) | `rootless-quadlet-deploy` §2; `reverse-proxy-hardening` §11 |
| DDoS | Minimal exposed services, L3/L4 filtering upstream plus L7 limits and WAF, admin reachable during an attack, degraded mode, tested response procedure | `reverse-proxy-hardening` §6, §10, §11 |
| RAG R1–R35 | RAG pipeline security | `offline-llm-orchestrator` §2, §3, §5, §6, §7.1 |
| Agentic AI | Action classes, approval outside the agent, deterministic authorization, emergency stop, agent logs | `offline-llm-orchestrator` §7.1 |
