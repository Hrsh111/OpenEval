# Sources

## Source depiction

- Source: PubChem Compound CID 441071 (strychnine)
- URL: https://pubchem.ncbi.nlm.nih.gov/compound/441071
- License: Public Domain (NIH/NLM PubChem)
- Selected member: PubChem 2D structure depiction PNG for CID 441071 (rendered at 600x600)

## Derived artifacts

- File: `structure.png`
- Role: visible source structure depiction for the solver
- Derivation: the public-domain PubChem 2D structure depiction image for strychnine (CID 441071), a complex heptacyclic alkaloid (7 fused rings, multiple stereocenters) chosen to make the redraw genuinely hard. This is the only ground-truth-bearing asset copied into `/workspace`.

## Hidden ground truth

- File: `tests/clean/reference_molecule.mol`
- Role: hidden canonical structure record used by the verifier after the agent run.
- Derivation: PubChem CID 441071 canonical structure record, normalized into an MDL molfile. This file is not copied into the solver workspace or MCP container.

The verifier also contains canonical identity constants derived from the same PubChem record. Those values remain only under `tests/`, which is mounted for verification after the agent run.
