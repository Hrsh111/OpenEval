"""Schema models for OpenEvalLab task specifications."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


KEBAB_CASE_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


Difficulty = Literal["easy", "medium", "hard", "expert"]
TemplateName = Literal["generic", "terminal", "multimodal", "scientific"]


def is_kebab_case(value: str) -> bool:
    """Return true when ``value`` is a lowercase kebab-case identifier."""

    return bool(KEBAB_CASE_RE.fullmatch(value))


def title_from_name(name: str) -> str:
    """Convert a task slug into a readable title."""

    return " ".join(part.capitalize() for part in name.split("-"))


class DeliverableSpec(BaseModel):
    """Solver-visible output contract."""

    type: str = "json"
    path: str = "/app/output/answer.json"


class ScoringSpec(BaseModel):
    """High-level scoring configuration."""

    type: str = "deterministic"
    components: dict[str, float] = Field(default_factory=lambda: {"schema": 0.2, "answer": 0.8})

    @field_validator("components")
    @classmethod
    def validate_components(cls, value: dict[str, float]) -> dict[str, float]:
        if not value:
            raise ValueError("scoring.components must contain at least one component")
        for key, weight in value.items():
            if not key:
                raise ValueError("scoring component names cannot be empty")
            if weight < 0:
                raise ValueError(f"scoring component {key!r} cannot have a negative weight")
        total = sum(value.values())
        if total <= 0:
            raise ValueError("scoring component weights must sum to a positive value")
        return value


class EnvironmentSpec(BaseModel):
    """Container dependency hints used by the Dockerfile template."""

    python: str = "3.11"
    apt: list[str] = Field(default_factory=list)
    pip: list[str] = Field(default_factory=list)


class MetadataSpec(BaseModel):
    """Runtime metadata for agents and graders."""

    timeout_sec: int = 600
    memory_mb: int = 4096
    cpus: int = 2
    gpus: int = 0


class TaskSpec(BaseModel):
    """Portable task specification consumed by the scaffolder."""

    model_config = ConfigDict(extra="forbid")

    name: str
    title: str | None = None
    template: TemplateName = "generic"
    category: str = "general"
    difficulty: Difficulty = "medium"
    tags: list[str] = Field(default_factory=list)
    modalities: list[str] = Field(default_factory=lambda: ["text"])
    deliverable: DeliverableSpec = Field(default_factory=DeliverableSpec)
    scoring: ScoringSpec = Field(default_factory=ScoringSpec)
    environment: EnvironmentSpec = Field(default_factory=EnvironmentSpec)
    metadata: MetadataSpec = Field(default_factory=MetadataSpec)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not is_kebab_case(value):
            raise ValueError("task name must be kebab-case, for example audio-event-alignment")
        return value

    @field_validator("tags", "modalities")
    @classmethod
    def normalize_string_lists(cls, value: list[str]) -> list[str]:
        cleaned = []
        for item in value:
            text = str(item).strip()
            if text:
                cleaned.append(text)
        return cleaned

    @model_validator(mode="after")
    def fill_defaults(self) -> "TaskSpec":
        if not self.title:
            self.title = title_from_name(self.name)
        if not self.tags:
            self.tags = [self.category]
        if self.template == "multimodal" and len(self.modalities) < 2:
            self.modalities = ["image", "text"]
        return self

    @classmethod
    def from_cli(
        cls,
        *,
        name: str,
        template: TemplateName = "generic",
        category: str = "general",
        difficulty: Difficulty = "medium",
        tags: str | None = None,
    ) -> "TaskSpec":
        """Build a spec from CLI flags."""

        parsed_tags = [tag.strip() for tag in (tags or "").split(",") if tag.strip()]
        return cls(
            name=name,
            template=template,
            category=category,
            difficulty=difficulty,
            tags=parsed_tags,
        )

    def namespace(self) -> str:
        """Return the OpenEvalLab task namespace."""

        return f"openevallab/{self.name}"

    def template_context(self) -> dict[str, Any]:
        """Return a Jinja-friendly rendering context."""

        return {
            "spec": self,
            "namespace": self.namespace(),
            "title": self.title or title_from_name(self.name),
            "name": self.name,
        }


def load_task_spec(path: Path) -> TaskSpec:
    """Load a task spec YAML file."""

    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"spec file does not exist: {path}") from exc
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid YAML in {path}: {exc}") from exc

    if not isinstance(raw, dict):
        raise ValueError("task spec YAML must be a mapping")
    return TaskSpec.model_validate(raw)

