# Verifier Design

The verifier is the benchmark contract. It should be simple enough to audit and
strict enough to make scores meaningful.

## Verifier Structure

Use `tests/test_outputs.py` as the main grader. It should:

- Locate the deliverable under `/app/output`.
- Validate the output schema.
- Load hidden reference data.
- Compute component scores.
- Print diagnostics and a final score.
- Exit nonzero when the output is malformed or missing.

## Robust Checks

Prefer structured parsing over string matching. For JSON deliverables, parse the
file and validate fields before scoring. For numeric outputs, document units and
tolerances. For rankings or sets, use pairwise or per-item metrics where they
better match the task.

## Reference Data

Reference files should be minimal, deterministic, and verifier-only. Keep them
separate from solver-visible resources. When a reference is generated
procedurally, include the generation script and seed in a non-solver path.

## Diagnostics

Diagnostics help authors debug tasks, but they should not leak hidden answers in
hosted runs. A good diagnostic reports counts, component scores, and validation
errors without revealing every reference label.

