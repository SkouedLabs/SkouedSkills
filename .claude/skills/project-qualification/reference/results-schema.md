# results.json

One file per run in `qualification/reports/<run-id>/results.json`, UTF-8. `build_report.py` validates it, computes the counts, the feature statuses and the verdict, and writes `report.html` beside it. Keys not listed here are ignored.

## Top level
| Key | Type | Required | Content |
|---|---|---|---|
| `schema_version` | integer | yes | `1` |
| `project` | object | yes | `name` (required), `version`, `commit`, `branch` |
| `run` | object | yes | `id` (required, `YYYYMMDD-HHMMSS`), `started`, `finished` (UTC ISO 8601), `asvs_level` (`L1`, `L2`, `L3`), `sensitivity_level` (1–3), `intrusive` (boolean), `layers` (list of layer names), `operator` |
| `scope` | object | yes | `targets` (list of URLs or service names tested), `excluded` (list), `notes` |
| `environment` | list | no | `{name, version, image}`: container engine, compose, each tool with its image digest |
| `features` | list | no | `{id, title, priority, claimed}`: `priority` `must`, `should` or `could`; `claimed` is the status in `docs/progress.md` (`done`, `in progress`, `planned`); `criteria` lists the acceptance criteria from the specification as `{id, title}` (`F-01-AC2`) |
| `measures` | list | no | `{id, title, source, status, checks, note}`: `status` `verified`, `contradicted` or `not_verified`; `source` says where it is declared (`specification §6`, `CLAUDE.md`) |
| `categories` | list | yes | `{id, title, checks}`, in catalogue order |
| `implementation_gaps` | list | no | see below |
| `tasks` | list | no | see below |

## Check
| Key | Required | Content |
|---|---|---|
| `id` | yes | Catalogue ID (`API-06`); variants get a suffix (`UI-02/dashboard-320-dark`) |
| `title` | yes | Short title |
| `status` | yes | `pass`, `fail`, `not_implemented`, `skipped`, `blocked` |
| `severity` | yes for `fail` and `not_implemented` | `critical`, `high`, `medium`, `low`, `info`; for other statuses, the severity the check would have |
| `feature` | no | Feature ID (`F-03`) or list of IDs |
| `criterion` | no | Acceptance criterion ID (`F-03-AC1`) the check covers; required for `FUN-*` checks |
| `asvs` | no | ASVS requirement (`V3.4.1`) |
| `steps` | no | What was done, reproducible |
| `expected`, `actual` | no | Expected and observed results |
| `reason` | yes for `skipped` and `blocked` | Why the check did not run |
| `evidence` | no | Text (response excerpt, log lines, tool output); tokens and cookies masked by the harness |
| `confidence` | no | `confirmed` (default) or `suspected` |
| `artifacts` | no | `{path, label}` relative to the run folder (`artifacts/ui/home-320-dark.png`) |
| `duration_ms` | no | Integer |

## Implementation gap
`{id, kind, title, feature, location, evidence, confidence, checks}`: `kind` is `missing`, `stub`, `claimed`, `contradicted`, `dead-config` or `undocumented`; `location` is `path:line` or a route; `confidence` is `confirmed` or `suspected`.

## Task
`{id, type, severity, title, feature, checks, suggestion}`: `id` is `Q1`, `Q2`…; `type` is `fix`, `rework` or `feature`; `checks` lists the check IDs behind it.

## Rules
- Write the file as checks run, so an interrupted run still has a report.
- A check that did not run is `skipped` or `blocked` with a `reason`, never `pass`.
- A failure with severity `info` (an accepted deviation, such as a CIS control the stack deliberately does not apply) is listed in the findings but does not change the verdict. Its `actual` or `evidence` names the threat model entry that accepts it.
- Coverage is computed, never written: a criterion is tested when at least one of its checks ran (`pass`, `fail` or `not_implemented`) and passed when all of its checks pass. A feature claimed `done` with an untested criterion adds a reservation to the verdict.
- Evidence is short: the lines that prove the result, not whole responses. Long tool outputs go to `artifacts/` as files.
- Images embedded in the report: PNG, JPEG, GIF or WebP inside the run folder, under the size cap (`--max-image-kb`, 1500 by default). Other artifacts are linked, not embedded.
- No secret, real personal data or production hostname in any field. The builder masks common token and cookie patterns again, as a second barrier.

## Minimal example
```json
{
  "schema_version": 1,
  "project": {"name": "Example App", "version": "0.3.0", "commit": "3f2c1ab"},
  "run": {"id": "20261212-143000", "asvs_level": "L2", "sensitivity_level": 2, "intrusive": false,
          "layers": ["static", "api"]},
  "scope": {"targets": ["https://app.qa.test:8443"], "excluded": [], "notes": "Throwaway qa stack"},
  "features": [{"id": "F-01", "title": "Projects list", "priority": "must", "claimed": "done",
                "criteria": [{"id": "F-01-AC1", "title": "A user sees only their own projects"}]}],
  "categories": [
    {"id": "fun", "title": "Functional", "checks": [
      {"id": "FUN-F-01-1", "title": "Own projects only", "status": "pass", "severity": "high",
       "feature": "F-01", "criterion": "F-01-AC1", "steps": "GET /api/v1/projects as qa.user1 and qa.user2"}
    ]},
    {"id": "api", "title": "API", "checks": [
      {"id": "API-06", "title": "Pagination and page size", "status": "fail", "severity": "medium",
       "feature": "F-01", "steps": "GET /api/v1/projects?page_size=500 as qa.user1",
       "expected": "422 or 100 items", "actual": "200 with 500 items"}
    ]}
  ],
  "tasks": [{"id": "Q1", "type": "fix", "severity": "medium", "title": "Clamp page size to 100",
             "feature": "F-01", "checks": ["API-06"], "suggestion": "Add le=100 to the page_size query parameter"}]
}
```
