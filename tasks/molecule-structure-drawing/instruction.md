# Redraw the chemical structure

You are given `/workspace/structure.png`, a depiction of a single chemical
molecule.

Use the `computer` MCP tools and the on-screen chemistry editor only. Open and
study the structure image, then redraw the same molecule in the editor: place
every atom, bond, ring, and heteroatom so the drawn structure is chemically
identical to the depiction.

Do not use a terminal. Do not use shell commands, direct filesystem inspection,
code, scripts, generated structure files outside the editor, command-line
chemistry tools, or any non-editor structure-building workflow. Do not browse the
web, search the internet, query external sources, look up the compound, use
online resources, or use any internet/external-source lookup. All evidence you
use must come from the visible editor session and the provided structure image.
Do not copy `structure.png` as the answer or export it unchanged.

The target molecule is shown on screen in the "Target Structure" window; study it
there as you draw.

When the drawn molecule matches the depiction, export it from the editor as an
MDL molfile to `/workspace/molecule.mol`.

IMPORTANT — export early and often: as soon as you have drawn even part of the
molecule, export to `/workspace/molecule.mol`, and re-export as you add more atoms
and bonds. The grader only ever sees that file, so a partial-but-saved structure
scores partial credit, while unsaved work scores zero. Do not wait until the end.

Your final deliverable is:

- `/workspace/molecule.mol` - an MDL molfile (.mol) of the redrawn molecule

Grading is based on the canonical structure identity between your exported
`molecule.mol` and the reference molecule; use the editor to reconstruct the
structure and produce that export.

You have a limited time budget. Call the `time_remaining` tool periodically to see how many seconds you have left. When `remaining_sec` drops below ~120, STOP adding new work and immediately export/save your final deliverable so it is captured and graded — unsaved work scores zero.
