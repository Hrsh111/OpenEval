# Task Format

OpenEvalLab tasks are self-contained directories with solver instructions,
runtime configuration, tests, source documentation, and hidden reference data.

## Directory Layout

```text
tasks/<task-name>/
├── instruction.md
├── task.toml
├── Dockerfile
├── solve.sh
├── test.sh
├── tests/
│   └── test_outputs.py
├── solution/
│   └── solve.sh
├── reference/
│   └── expected_output.json
├── environment/
│   └── resources/
├── README.md
└── SOURCES.md
```

## Required Files

- `instruction.md`: solver-facing task statement. It must describe the
  deliverable path and output format.
- `task.toml`: namespace, metadata, scoring, and environment limits.
- `Dockerfile`: reproducible container for solving and grading.
- `solve.sh`: convenience entry point for the reference solution.
- `test.sh`: verifier entry point. It must be executable.
- `tests/test_outputs.py`: deterministic grader.
- `solution/solve.sh`: reference solution.
- `reference/expected_output.json`: hidden reference output for local grading.
- `SOURCES.md`: asset provenance and licenses.

## Naming

Task folder names use lowercase kebab-case, for example
`audio-event-alignment`. The `task.toml` name must use the neutral namespace:

```toml
name = "openevallab/audio-event-alignment"
```

## Solver-Visible And Hidden Files

The solver should receive instructions, resources, and any allowed starter
files. Hidden references and verifier-only data should live under `reference/`
or a test-only directory and should not be exposed in hosted evaluation runs.

