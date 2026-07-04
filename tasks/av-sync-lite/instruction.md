# Audio Video Synchronization Lite

You are working in a multimodal benchmark environment. Use the provided assets
under `/app/data` and combine evidence across modalities to produce the required
structured output.

## Task

Replace this scaffold with a task that genuinely requires multiple modalities,
such as audio plus video timing, image plus metadata reconciliation, or visual
events plus text constraints. Avoid designs where a single modality is enough.

## Deliverable

Write the required result to:

`/app/output/sync_events.json`

Expected deliverable type: `json`.

## Scoring

The verifier uses deterministic checks with these component weights:

- `schema`: 0.1
- `event_detection`: 0.2
- `timing`: 0.5
- `sync_model`: 0.2


## Constraints

- Do not use network access.
- Use evidence from all required modalities.
- Keep outputs reproducible across runs.
- Document media sources and licenses in `SOURCES.md`.

