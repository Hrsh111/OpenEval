# Writing Good Benchmarks

A strong benchmark task measures a capability that matters and gives a
deterministic answer about performance. It should be hard for the right reason:
the solver must understand the task, inspect the artifacts, use tools, and
produce a verifiable result.

## Good Task Properties

- The task has a concrete deliverable with a known path and schema.
- The solution requires reasoning, not just copying a visible answer.
- Inputs are small enough to inspect but rich enough to prevent shortcuts.
- The grader can assign full or partial credit without a language-model judge.
- Source assets and licenses are documented.
- Runtime limits match the expected tool use.

## Avoid Weak Tasks

- Do not make the answer obvious from filenames or metadata.
- Do not rely on a single global offset when the intended skill is alignment.
- Do not let one modality solve a task that claims to be multimodal.
- Do not use brittle exact matching for naturally noisy numeric estimates.
- Do not expose reference answers in solver-visible locations.

## Task Author Checklist

- Define the deliverable first.
- Decide what evidence the solver must use.
- Create hidden references before writing the verifier.
- Add partial-credit scoring where estimates or structured outputs can be
  mostly correct.
- Run the reference solution from a clean container.
- Package the task and inspect the ZIP contents before release.

