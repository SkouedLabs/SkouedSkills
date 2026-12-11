---
description: Define a project: interview, specification, progress tracking and project CLAUDE.md
argument-hint: [short project idea]
---
Use the `project-discovery` skill to define a new project. Start from this idea, if any: $ARGUMENTS

Follow the skill's procedure: ask the questions in batches with AskUserQuestion, skip what is already known, recap, and only after confirmation write `docs/specification.md`, `docs/progress.md` and `CLAUDE.md` in the target project directory (for an existing project, infer from the code first and ask only about gaps).
