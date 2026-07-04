"""Command line interface for OpenEvalLab task generation."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError
from rich.console import Console
from rich.table import Table

from .packager import package_task
from .runner import TaskRunner
from .scaffolder import TaskScaffolder
from .schema import Difficulty, TaskSpec, TemplateName, load_task_spec
from .validator import TaskValidator, ValidationReport


app = typer.Typer(
    name="taskgen",
    help="Generate, validate, package, and run deterministic benchmark tasks.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def new(
    name: Annotated[str, typer.Option(help="Kebab-case task name.")],
    template: Annotated[TemplateName, typer.Option(help="Template family.")] = "generic",
    category: Annotated[str, typer.Option(help="Task category.")] = "general",
    difficulty: Annotated[Difficulty, typer.Option(help="Task difficulty.")] = "medium",
    tags: Annotated[str | None, typer.Option(help="Comma-separated tags.")] = None,
    out: Annotated[Path, typer.Option(help="Parent output directory.")] = Path("tasks"),
    force: Annotated[bool, typer.Option(help="Overwrite an existing task folder.")] = False,
) -> None:
    """Create a new benchmark task scaffold."""

    try:
        spec = TaskSpec.from_cli(
            name=name,
            template=template,
            category=category,
            difficulty=difficulty,
            tags=tags,
        )
        result = TaskScaffolder().scaffold(spec, out, force=force)
    except (ValidationError, ValueError, FileExistsError) as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1) from exc

    console.print(f"[green]Created[/green] {result.task_path}")
    console.print(f"Generated {len(result.files)} files.")


@app.command("from-spec")
def from_spec(
    spec_path: Annotated[Path, typer.Argument(help="YAML task specification.")],
    out: Annotated[Path, typer.Option(help="Parent output directory.")] = Path("tasks"),
    force: Annotated[bool, typer.Option(help="Overwrite an existing task folder.")] = False,
) -> None:
    """Create a task from a YAML specification."""

    try:
        spec = load_task_spec(spec_path)
        result = TaskScaffolder().scaffold(spec, out, force=force)
    except (ValidationError, ValueError, FileExistsError) as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1) from exc

    console.print(f"[green]Created[/green] {result.task_path}")
    console.print(f"Template: {spec.template}; deliverable: {spec.deliverable.path}")


@app.command()
def validate(task_path: Annotated[Path, typer.Argument(help="Task directory to validate.")]) -> None:
    """Validate a benchmark task directory."""

    report = TaskValidator().validate(task_path)
    _print_validation_report(report)
    if not report.ok:
        raise typer.Exit(1)


@app.command()
def pack(
    task_path: Annotated[Path, typer.Argument(help="Task directory to package.")],
    out: Annotated[Path, typer.Option(help="Output directory for ZIP archives.")] = Path("dist"),
) -> None:
    """Create a clean ZIP archive for a task."""

    try:
        result = package_task(task_path, out)
    except FileNotFoundError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1) from exc

    console.print(f"[green]Packaged[/green] {result.zip_path}")
    console.print(f"Included {result.included_files} files; excluded {result.excluded_files} files.")


@app.command("run")
def run_task(task_path: Annotated[Path, typer.Argument(help="Task directory to run locally.")]) -> None:
    """Build a task container, run its solution, and execute tests."""

    try:
        result = TaskRunner().run(task_path)
    except FileNotFoundError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1) from exc

    console.print(f"Image: {result.image}")
    console.print(f"Logs: {result.log_dir}")
    if result.reward is not None:
        console.print(f"Reward: {result.reward}")
    if not result.ok:
        console.print("[red]Run failed. See logs for details.[/red]")
        raise typer.Exit(1)
    console.print("[green]Run passed.[/green]")


def _print_validation_report(report: ValidationReport) -> None:
    table = Table(title=f"Validation: {report.task_path.name}", show_lines=False)
    table.add_column("Status", style="bold")
    table.add_column("Check")
    table.add_column("Message")

    for check in report.checks:
        status = "[green]PASS[/green]" if check.passed else "[red]FAIL[/red]"
        table.add_row(status, check.name, check.message)
    console.print(table)

    if report.ok:
        console.print("[green]Validation passed.[/green]")
    else:
        console.print(f"[red]Validation failed with {len(report.failed)} failing check(s).[/red]")

