# Functional test plan template

Copy to `qualification/test-plan.md` and fill it from `docs/specification.md`, the API schema and the code. Keep the section names and order. A section that does not apply is removed, with one line in Exclusions saying why.

The plan is versioned with the harness (`qualification/` is tracked, its `reports/` is not). A later run updates it: a new criterion gets a new test ID, a removed one is marked `removed`, IDs are never reused.

```markdown
# Functional test plan: <project name>

Source: docs/specification.md (<commit>), API schema (<path or route>). Updated: <YYYY-MM-DD>.

## 1. Criteria
| Feature | Criterion | Test | Layer | Data | Status |
|---|---|---|---|---|---|
| F-01 Projects list | F-01-AC1 A user sees only their own projects | FUN-F-01-1 | API | dataset `two-users` | planned |
| F-01 Projects list | F-01-AC2 The list is sorted by last update | FUN-F-01-2 | API, UI | dataset `many-projects` | planned |

Status: `planned`, `automated` (harness test exists), `manual` (steps below), `not tested` (reason in Exclusions).

## 2. Operations × roles
| Operation | Route or page | admin | user | viewer | unnamed role |
|---|---|---|---|---|---|
| Create project | POST /api/v1/projects | allow | allow | deny | deny |
| Archive project | POST /api/v1/projects/{id}/archive | allow | own only | deny | deny |

"allow" checks the result (status, body, database row, audit entry), not only the status code. Refusals are covered by the AZ layer; this table only adds the operations it does not list.

## 3. Data variations
| Input | Rule | Values tested |
|---|---|---|
| project.name | 1–120 chars, required | empty, 1, 120, 121, whitespace only, emoji and RTL text, HTML markup |
| project.due_date | ISO date, not in the past | yesterday, today, 9999-12-31, `2026-02-30`, wrong type |

Forms with several fields: pairwise combinations (list the generated rows or the generator seed).

## 4. State transitions
| From | Action | To | Allowed |
|---|---|---|---|
| draft | publish | published | yes |
| archived | edit | - | no (409) |

## 5. Error paths
| Case | Trigger | Expected |
|---|---|---|
| Concurrent edit | two PATCH with the same version | second gets 409, no lost update |
| SMTP down | stop the mail stub | action succeeds, notification queued, admin alert |

## 6. User journeys
| Journey | Pages | Checked in API | Checked in database |
|---|---|---|---|
| Create then archive a project | list → form → detail → list | GET /api/v1/projects/{id} | projects.status = 'archived', audit row |

## 7. Lists
| List | Pagination | Sort columns | Filters | Export |
|---|---|---|---|---|
| Projects | 3 pages of 25 | name, updated_at (both directions) | status, owner | CSV, formula cells escaped |

## 8. Datasets
| Name | Content | Seeded by |
|---|---|---|
| two-users | qa.user1 and qa.user2, 3 projects each | harness fixture `seed_two_users` |

Synthetic data only (`example.com`, generic names).

## 9. Exclusions
| Item | Reason | Risk accepted by |
|---|---|---|
| Full combination of the 9 filter fields | 2^9 runs; pairwise covers each pair | <user, date> |
```

## Rules
- Every acceptance criterion of every feature appears in section 1, even when untested. Coverage in the report is computed from the `criterion` field of the checks, so the IDs here and in `results.json` must match.
- A criterion the specification leaves vague (no measurable result) is listed with status `not tested` and a question for the user; the run does not invent the expected result.
- A case found during the run that the plan did not foresee is added to the plan, not only to the report.
