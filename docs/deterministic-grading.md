# Deterministic Grading

Deterministic grading means the same output receives the same score every time.
This is the default OpenEvalLab grading model.

## Scoring Components

Break the score into named components in `task.toml`:

```toml
[scoring.components]
schema = 0.1
event_detection = 0.2
timing = 0.5
model_quality = 0.2
```

The verifier should print a final score in `[0, 1]` and, when useful, a JSON
diagnostic explaining component-level credit.

## Schema Checks

Start with format validation. A malformed deliverable should receive no credit
for downstream components because the grader cannot reliably interpret it.

Recommended checks:

- Required keys exist.
- Values have the expected types.
- Lists have valid lengths.
- Numeric values use documented units.
- Labels come from an allowed set.

## Partial Credit

Use partial credit when exact matching is too brittle:

- Numeric tolerance bands.
- Pairwise accuracy.
- Intersection-over-union for sets or regions.
- Monotonic score decay as error increases.
- Per-item averaging with clear caps.

## Anti-Gaming

Keep reference data out of solver-visible paths. Verify that shortcut answers
do not score well. Prefer multiple independent cases over one global pattern.
Print diagnostics, but avoid printing hidden answers during official grading.

