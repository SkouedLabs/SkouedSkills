---
description: Rework an existing project: inspect, build a prioritized work list from the latest qualification report and known issues, then fix item by item
argument-hint: [what to rework, or a qualification report path]
---
Use the `project-discovery` skill, section 10 (existing project), to rework the project in the current directory. Focus, if any: $ARGUMENTS

Follow the skill's procedure: inspect the project and ask only what the code cannot show, read `docs/specification.md`, `docs/progress.md` and the latest `qualification/reports/*/results.json` if one exists, build the ordered work list (R1, R2, ...) as described in section 10.6, ask which items to do now, defer or drop, and only then change code: failing test first, minimal fix, tests through the container engine, progress file updated after each item. Recommend a new `/qualify-project` run at the end. Never stage or commit anything.
