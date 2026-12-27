from pathlib import Path
import typer
from rich.console import Console
from engine.parser import analyze
from engine.rewriter import propose
from pglast.parser import ParseError

app = typer.Typer()


@app.command()
def check(file: Path, format: str = "text", fix: bool = False, database: bool = False):
    try:
        sql = file.read_text(encoding="utf-8-sig")
        if database:
            import os
            from engine.enricher import inspect_sql

            report = inspect_sql(sql, os.getenv("MIGLINT_DSN"))
        else:
            report = analyze(sql)
        if fix:
            propose(sql, report)
    except (ParseError, OSError, ValueError) as e:
        import json

        typer.echo(json.dumps({"error": str(e)}) if format == "json" else str(e))
        raise typer.Exit(2)
    if format == "json":
        typer.echo(report.model_dump_json())
    else:
        console = Console(highlight=False, markup=False)
        console.print(report.mode, len(report.findings), "findings")
        for f in report.findings:
            console.print(
                f.rule,
                f.severity,
                f.line,
                f.table,
                f.lock,
                f.hazard,
                f.mitigation,
                f.score if f.score is not None else "",
            )
        if fix:
            console.print(
                "Review required" if report.review else "Autocommit candidate",
                *report.notes,
                report.proposal,
                sep="\n"
            )
    if any(f.severity == "ERROR" for f in report.findings):
        raise typer.Exit(1)


@app.command()
def fix(file: Path, database: bool = False):
    check(file, "text", True, database)


if __name__ == "__main__":
    app()
