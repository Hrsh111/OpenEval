# Multimodal Task Design

Multimodal tasks should genuinely require more than one modality. If a solver
can solve the benchmark from audio alone, image alone, or text alone, the task
is not testing multimodal reasoning.

## Useful Patterns

- Audio-video synchronization where both visible events and sound timings are
  needed.
- Image plus tabular metadata where neither source fully determines the answer.
- Scientific plots plus raw measurements that must be reconciled.
- Video event localization with textual constraints.

## Failure Modes

- A single global shift solves every case.
- Filenames reveal the answer.
- Text metadata duplicates the image or audio content.
- The verifier rewards plausible prose instead of structured evidence.
- The task can be solved by counting files or reading hidden artifacts.

## Design Checklist

- State which modalities are required.
- Add distractors that make unimodal shortcuts unreliable.
- Use multiple examples with different local patterns.
- Score modality-dependent subskills separately.
- Keep media small enough for practical local runs.

