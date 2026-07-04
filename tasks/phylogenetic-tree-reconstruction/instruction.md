# Reconstruct a phylogenetic tree

You are given `/workspace/sequences.fasta` — 8 unaligned mitochondrial
cytochrome b (CYTB) gene sequences from 8 mammals (real NCBI data; the FASTA
labels are the species names: Human, Chimpanzee, Gorilla, Orangutan, Mouse, Rat,
Dog, Cat). A photo guide of the eight species is shown on screen in the "Species
Guide" window (and at `/workspace/species_guide.png`) for reference — the tree
itself must be inferred from the sequences, not from prior knowledge.

Use the `computer` MCP tools and the on-screen **SeaView** GUI only. Working
entirely inside SeaView:

1. Open the sequences (`sequences.fasta` is already loaded in SeaView; if not,
   use `File -> Open`).
2. Align them — e.g. SeaView's `Align` menu (`Align all` with muscle or
   clustalo).
3. Build a phylogenetic tree — the `Trees` menu (e.g. Distance / BioNJ,
   Parsimony, or PhyML).
4. Export/save the tree in **Newick** format to `/workspace/tree.nwk`, keeping
   the species names as the leaf labels.

Do not use a terminal. Do not use shell commands, direct filesystem inspection,
code, scripts, command-line alignment or tree tools, or any non-SeaView
workflow. Do not browse the web, search the internet, query external sources, or
look up the phylogeny / the relationships between these species. All evidence you
use must come from the visible SeaView session and the provided sequences.

Your final deliverable is:

- `/workspace/tree.nwk` — a phylogenetic tree in Newick format, with the 8
  species names as leaf labels.

IMPORTANT — export early and often: as soon as you have built any tree, export it
to `/workspace/tree.nwk` from SeaView's tree window (Newick / "Save tree" / "Save
as Newick"), and re-export if you improve the alignment or rebuild the tree. The
grader only ever sees that file, so a saved-but-imperfect tree scores partial
credit, while unsaved work scores zero. Do not wait until the end.

Grading is based on how well your tree's groupings (clades) match the true
mammalian phylogeny: each correctly recovered grouping (e.g. Human+Chimpanzee,
Mouse+Rat, Dog+Cat, and the primate groupings) earns partial credit.

You have a limited time budget. Call the `time_remaining` tool periodically to
see how many seconds you have left. When `remaining_sec` drops below ~120, STOP
adding new work and immediately export/save `/workspace/tree.nwk` so it is
captured and graded — unsaved work scores zero.
