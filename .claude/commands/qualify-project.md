---
description: Qualify a project end to end and produce an HTML qualification report with the gaps and tasks found
argument-hint: [layers or focus, e.g. "api ui", "auth with SSO", "security only"]
---
Use the `project-qualification` skill to qualify the project in the current directory. Focus, if any: $ARGUMENTS

Follow the skill's procedure: read the specification and progress files, confirm the plan (layers, identity servers, intrusion level, UI matrix), prepare the `qualification/` harness, start an isolated qa stack, run the layers, write `results.json`, build the HTML report under `qualification/reports/`, tear the stack down, then present the verdict, the implementation gaps and the proposed tasks. Offer `/rework-project` to act on them. Never touch production or the developer's data, never weaken a security measure to make a check run, and never stage or commit anything.
