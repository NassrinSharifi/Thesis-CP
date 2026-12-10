# Agent entry point

Before work, read `.agents/INSTRUCTIONS.md`, `.agents/RTK.md`, and all six
files in `.agents/rules/`. Read `docs/CP_MODEL_PLAN.md` and
`docs/PROJECT_STATUS.md` for the accepted decisions and current phase.
These explicit read instructions are required: nested support files are not
automatically project-wide instructions merely because they are in .agents.
The README is maintained project documentation, not an instruction source.

Use the December 10 research direction at the top of docs/CP_MODEL_PLAN.md
for every formulation, coding, solver, and experiment decision. Treat the
December 9 implementation as a comparison baseline. Explain the evidence
and physical implications of each proposed revision to the researcher.

Keep the active formulation and the CP-SAT implementation synchronized.
When changing the model or its solver encoding, update the affected
Python code, `formulation/main.tex`, and the compiled
`formulation/main.pdf` in the same change. Check that the equations,
implementation description, and reported validation match the code.
