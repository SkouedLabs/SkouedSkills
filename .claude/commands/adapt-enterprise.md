---
description: Adapt a project's Dockerfiles, base images and package installs to enterprise mirrors and registries
argument-hint: [project path, or a note such as "AlmaLinux, Nexus"]
---
Use the `enterprise-mirror-adapter` skill on the current project. Notes from the user, if any: $ARGUMENTS

Follow the skill's workflow: ask about mirrors, base OS per service, PostgreSQL rebuild, CA and credentials in one batch, run the inventory, show the dry-run diff and get confirmation before writing anything, then verify with the profile check and a build with only the mirror reachable. Never disable TLS verification and never put credentials in files or image layers.
