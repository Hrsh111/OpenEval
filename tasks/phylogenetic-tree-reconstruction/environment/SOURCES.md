# Sources

## Source sequences

- Source: NCBI RefSeq mammalian mitochondrial genomes (cytochrome b CDS)
- URL: https://www.ncbi.nlm.nih.gov/
- License: Public Domain (NCBI)
- Accessions (one cytochrome b CDS extracted from each complete mitogenome):
  - Human       NC_012920.1
  - Chimpanzee  NC_001643.1
  - Gorilla     NC_001645.1
  - Orangutan   NC_001646.1
  - Mouse       NC_005089.1
  - Rat         NC_001665.2
  - Dog         NC_002008.4
  - Cat         NC_001700.1

## Derived artifacts

- File: `sequences.fasta`
- Role: the unaligned input sequences shown to the solver (the only ground-truth
  data copied into `/workspace`).
- Derivation: the cytochrome b (CYTB) coding sequence was extracted from each
  public-domain RefSeq mitogenome above with Biopython and written, unaligned, to
  a single FASTA file. The FASTA headers are the common species names
  (Human, Chimpanzee, Gorilla, Orangutan, Mouse, Rat, Dog, Cat), which serve as
  the leaf labels the solver must preserve in the exported tree.

See `solution/build_reference.py` for the exact, documented regeneration
procedure (efetch -> CYTB CDS extraction -> mafft alignment -> FastTree). The
committed `sequences.fasta` is already real NCBI data; regeneration requires
internet access.

## Hidden ground truth

- File: `tests/clean/reference_tree.nwk`
- Role: hidden gold-standard tree used by the verifier after the agent run.
- Derivation: the canonical, well-established mammalian species tree over these 8
  taxa,
  `((((Human,Chimpanzee),Gorilla),Orangutan),((Mouse,Rat),(Dog,Cat)));`,
  which is topologically identical to the FastTree tree built from
  `sequences.fasta` (kept for provenance at `solution/fasttree_cytb.nwk`). The
  verifier scores the agent's tree by bipartition recall against this reference;
  the reference is not copied into the solver workspace or MCP container.

## Species guide image (human-viewable visual asset)

- File: `species_guide.png` — a labelled photo montage of the 8 species, shown on
  screen and copied to `/workspace`. It provides visual context only and does not
  reveal the phylogeny. Assembled from the following Wikimedia Commons images
  (each used under its stated license, with attribution):
  - Human — "Akha_cropped_hires.JPG" by Weltenbummler84, CC BY-SA 2.0 DE
  - Chimpanzee — "015_Chimpanzee_at_Kibale_forest_National_Park_Photo_by_Giles_Laurent" by Giles Laurent, CC BY-SA 4.0
  - Gorilla — "Male_gorilla_in_SF_zoo.jpg" by Brocken Inaglory, CC BY-SA 3.0
  - Orangutan — "Tanjung_Puting30477.jpg" by Nanosanchez, CC BY-SA 4.0
  - Mouse — "Mouse_white_background.jpg" (Ilmari Karonen et al.), Public domain
  - Rat — "Brown_rat_(Rattus_norvegicus)_Drenthe_2.jpg" by Charles J. Sharp, CC BY-SA 4.0
  - Dog — "Huskiesatrest.jpg" by M. Rehemtulla, CC BY 2.0
  - Cat — "Cat_August_2010-4.jpg" by Alvesgaspar, CC BY-SA 3.0
  Source: https://commons.wikimedia.org/
