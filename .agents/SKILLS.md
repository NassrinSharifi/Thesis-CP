# Skills and agent support

Project-specific graphify lives in `.agents/skills/graphify/`. Claude uses
the same project skills and rules via `.claude/skills` and `.claude/rules`
junctions. Root AGENTS.md explicitly routes Codex to the support files.

Global scientific skills remain in `C:\Users\Nassrin Sharifi\.agents\skills`.
Codex discovers that location directly. Entries under `.codex/skills` make
those shared skills visible there too, without copying their contents.
New migrated Claude-only skills are installed in `.codex/skills`.

See `skill-audit.json` and `SETUP_REPORT.md` here for source paths, checksums,
copied versions, and compatibility notes. Claude-only tool instructions do
not provide Claude tools to Codex; use available native tools when equivalent
and report missing dependencies rather than pretending to execute them.

Global libraries are not embedded into the project. New sessions/turns refresh
skill discovery; if a new skill does not appear, restart the app/session.
