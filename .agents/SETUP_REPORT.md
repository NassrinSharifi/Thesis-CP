# Agent setup update - 2026-12-04

The six original project rule categories were reviewed and adapted: identity,
formulation, project layout, Python, LaTeX, and vault notes. Python conventions,
NumPy docstrings, environment policy, equation/table style, and LaTeX preamble
are retained. Paths now target Thesis-CP. Formulation implementation targets
CP-SAT rather than Pyomo; accepted user decisions are not re-asked. Index
meanings must be reconciled with generic module instances. The vault rule's
automatic commit was replaced with explicit user authorization. Old files
remain unchanged in archive/rev3/instructions/ and this update's backup.

Agent support is under .agents/. Root AGENTS.md and CLAUDE.md are discovery
entry points. .claude/rules and .claude/skills share the same directories.
README remains a living project document with an explicit maintenance rule.
RTK guidance moved from the project root into .agents/RTK.md.

All active global Claude skills, including synced skills, were inventoried;
trash, staging/replaced copies, caches, and credentials were excluded. The
44 existing shared skills remain unchanged and are visible via Codex-folder
junctions. Claude-only find-skills is copied; the Persian guide gains an
entry point. Existing Codex graphify is retained and the differing Claude
version is preserved separately. Each synced workflow is installed with a
claude- prefix and preserved original variants to avoid shadowing native
skills. Claude-specific tools are not installed or made available by this.

Files and frontmatter were checked; all copied source resources were hashed.
No individual scientific workflow or external Claude integration was run.
Original global Claude files, shared scientific skills, thesis project, and
vault remain unchanged. No packages or environments were installed.

Discovery references:
- https://learn.chatgpt.com/docs/build-skills
- https://learn.chatgpt.com/docs/agent-configuration/agents-md

The initial docs/scaffold_manifest.json records the initial migration. It is
not an assertion that files intentionally updated here retain initial hashes.
See .agents/update_manifest.json for this update's staged content checksums.
