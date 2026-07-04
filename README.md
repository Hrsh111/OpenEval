# OpenEvalLab

OpenEvalLab is a lightweight framework for creating Dockerized, deterministic AI evaluation benchmarks for LLM agents across terminal, multimodal, and scientific reasoning tasks.

It includes a task generator, validator, packager, local runner, reusable templates, and a suite of original benchmark tasks designed to test model reasoning under reproducible evaluation conditions.

## What This Is

OpenEvalLab provides a Python CLI named `taskgen` for creating, validating,
packaging, migrating, and locally running benchmark tasks. It is built for task
authors who want reproducible environments, clear scoring contracts, and clean
release artifacts.

## Why This Matters

Modern AI agents need more than static Q&A benchmarks. They need reproducible tasks with clear environments, hidden oracle outputs, deterministic scoring, and robust validation. OpenEvalLab is designed to make those benchmarks easier to create, test, and share.

## Features

- Generate complete task scaffolds from CLI flags or YAML specs.
- Validate task structure, metadata, namespaces, and repository hygiene.
- Package tasks into clean ZIP archives.
- Migrate existing task folders into a neutral OpenEvalLab namespace.
- Build and run tasks locally with Docker.
- Provide templates for terminal, multimodal, scientific, and generic tasks.
- Encourage deterministic graders with explicit scoring weights.

## Included Benchmark Tasks

- [av-sync-event-repair](tasks/av-sync-event-repair)
- [occlusion-depth-ordering](tasks/occlusion-depth-ordering)
- [nuclei-census](tasks/nuclei-census)
- [flute-partita-sight-reading](tasks/flute-partita-sight-reading)
- [visual-dataflow-classification](tasks/visual-dataflow-classification)
- [phylogenetic-tree-reconstruction](tasks/phylogenetic-tree-reconstruction)
- [molecule-structure-drawing](tasks/molecule-structure-drawing)
- [demo-task](tasks/demo-task)
- [av-sync-lite](tasks/av-sync-lite)

## Quickstart

```bash
pip install -e .

python -m taskgen new \
  --name demo-task \
  --template generic \
  --out tasks/

python -m taskgen validate tasks/demo-task
python -m taskgen from-spec examples/task_spec.yaml --out tasks/
python -m taskgen pack tasks/demo-task --out dist/
python -m taskgen run tasks/demo-task
```

## Task Structure

```text
tasks/demo-task/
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

## Creating A Task

```bash
python -m taskgen new \
  --name audio-event-alignment \
  --template multimodal \
  --category audio-video-sync \
  --difficulty hard \
  --tags audio,video,synchronization,ffmpeg \
  --out tasks/
```

For richer configuration, use a YAML spec:

```bash
python -m taskgen from-spec examples/task_spec.yaml --out tasks/
```

## Validating A Task

```bash
python -m taskgen validate tasks/demo-task
```

The validator checks required files, `task.toml`, executable test entry points,
deliverable instructions, neutral namespaces, blocked strings, and common
archive artifacts.

## Packaging A Task

```bash
python -m taskgen pack tasks/demo-task --out dist/
```

Packaging creates a clean ZIP and excludes repository metadata, macOS archive
artifacts, logs, temporary files, reward files, and local run outputs.

## Running A Task

```bash
python -m taskgen run tasks/demo-task
```

The runner builds the Docker image, executes the reference solution, runs the
verifier, prints a score when available, and stores logs under `logs/<task>/`.

## Example Task Types

- Terminal repair tasks: inspect files, modify code, run tests.
- Multimodal alignment tasks: combine audio, video, images, and structured data.
- Scientific reconstruction tasks: infer a model from data and report outputs.
- Visual reasoning tasks: produce structured answers from generated images.
- Data workflow tasks: transform raw inputs into deterministic deliverables.

## Design Principles

- Deterministic grading over subjective judging.
- Hidden oracle outputs for local verifier comparison.
- Reproducible Docker environments.
- Explicit scoring criteria and component weights.
- Task and source licensing documentation.
- Multimodal tasks should require multiple modalities.
- Avoid single-global-shift or trivial shortcut solutions.
- Use soft scoring where exact matching is too brittle.
- Clean separation between solver-visible files and hidden reference files.

## Roadmap

- Template-specific verifier generators.
- Scorecard exports for benchmark suites.
- Richer task linting for shortcut detection.
- Optional registry metadata for public task collections.
- More example tasks covering terminal, multimodal, and scientific workflows.
