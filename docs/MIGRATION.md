# Scaffold and migration record

Date: 2026-12-04.
Source: `D:\My_Python_Projects\Thesis`.
Destination: `D:\My_Python_Projects\Thesis-CP`.

The new scaffold was prepared before transferring reference material.
Transfer policy: COPY, with no source deletion or edits. Shared data and the
original project remain usable. The snapshot is from the working tree;
no claim is made that it equals a clean Git commit.

Transferred: CP Python modules, their local data-loader dependency, CP LaTeX
and PDF, CP notebook, input workbooks, old parameter JSON, all results/cpsat
files, and historical instruction/command files for provenance. Active data
contains raw workbooks; old parameters remain in the archive.

Adapted: root AGENTS.md and Claude entry points now point to the accepted
new model plan. requirements.txt contains CP/data/plotting dependencies only.

Excluded: MILP implementation and reports, other notebooks/results, Git
history, editor state, Obsidian state, caches, LaTeX build intermediates,
machine-specific settings/hooks, installed skill bundles, and the old graph.
No dependencies were installed and no solver runs were launched.

Checks: SHA-256 equality for every transferred file; parse archived Python
and notebook JSON; verify the old data-loader dependency is present; hash
all scaffold files before deployment and verify destination equality.
Checks do not establish runtime compatibility or correctness of archived runs.

The separate vault at `D:\thesis-vault` was not changed. App project setup
is left to the user as requested. No new Git repository was initialized.
