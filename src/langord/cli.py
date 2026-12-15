"""Kommandolinjen: læser argumenter, kører testen og sætter exit code."""

import json
from pathlib import Path
from typing import Annotated
from urllib.parse import urlparse

import typer

from langord import browser, config, precheck
from langord.analysis import check_language
from langord.models import Report
from langord.report import render_text, to_dict
from langord.words import DEFAULT_TARGETS, DEFAULT_WORDS

EXIT_OK = 0
EXIT_PROBLEMS = 1
EXIT_ERROR = 2

MIN_WIDTH, MAX_WIDTH = 200, 3840

app = typer.Typer(
    add_completion=False,
    help="Stresstest en webside med lange danske ord og find det, der springer.",
)


def normalize_url(url: str) -> str:
    """Tilføj https:// hvis der ikke er angivet noget, og afvis andet end http, https og file."""
    if "://" not in url:
        url = "https://" + url
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https", "file"):
        raise ValueError(f"Kun http, https og file understøttes, ikke '{parsed.scheme}'")
    if parsed.scheme != "file" and not parsed.netloc:
        raise ValueError("Adressen mangler et domæne")
    return url


def _fail(message: str) -> typer.Exit:
    typer.secho(f"Fejl: {message}", fg=typer.colors.RED, err=True)
    return typer.Exit(EXIT_ERROR)


@app.command()
def main(
    url: Annotated[str, typer.Argument(help="Siden der skal testes, fx zrm.dk")],
    width: Annotated[
        list[int] | None,
        typer.Option("--width", "-w", help="Skærmbredde i px. Kan gentages."),
    ] = None,
    out: Annotated[Path | None, typer.Option("--out", "-o", help="Mappe til skærmbilleder")] = None,
    no_screenshots: Annotated[
        bool, typer.Option("--no-screenshots", help="Tag ingen skærmbilleder")
    ] = False,
    timeout: Annotated[
        float | None, typer.Option("--timeout", help="Sekunder før en side opgives", min=1)
    ] = None,
    as_json: Annotated[bool, typer.Option("--json", help="Skriv resultatet som JSON")] = False,
) -> None:
    # Rækkefølge: flag, så miljøvariabel, så langord.toml, så standardværdi.
    try:
        settings = config.load_settings()
    except config.ConfigError as e:
        raise _fail(str(e)) from e
    widths = width or settings.widths
    if timeout is None:
        timeout = settings.timeout
    if out is None:
        out = settings.out

    bad = [w for w in widths if not MIN_WIDTH <= w <= MAX_WIDTH]
    if bad:
        raise _fail(f"Bredder skal være mellem {MIN_WIDTH} og {MAX_WIDTH} px, fik {bad}")

    try:
        url = normalize_url(url)
    except ValueError as e:
        raise _fail(str(e)) from e

    # Hurtigt httpx-tjek, før browseren starter. En lokal fil har ingen server at spørge.
    if not url.startswith("file://"):
        try:
            final_url = precheck.check_url(url, timeout_s=timeout)
        except precheck.PrecheckError as e:
            raise _fail(str(e)) from e
        if final_url != url:
            typer.echo(f"Omdirigeret til {final_url}", err=True)
            url = final_url

    try:
        language, results = browser.run(
            url=url,
            widths=widths,
            words=list(DEFAULT_WORDS),
            targets=DEFAULT_TARGETS,
            timeout_s=timeout,
            out_dir=None if no_screenshots else out,
        )
    except browser.BrowserNotInstalledError as e:
        raise _fail(
            "Chromium kunne ikke startes. Kør først: uv run playwright install chromium"
        ) from e
    except browser.PageLoadError as e:
        raise _fail(f"Kunne ikke åbne {url}: {e}") from e

    report = Report(url=url, language_issues=check_language(language), widths=results)
    if as_json:
        typer.echo(json.dumps(to_dict(report), ensure_ascii=False, indent=2))
    else:
        typer.echo(render_text(report))
    raise typer.Exit(EXIT_PROBLEMS if report.has_problems else EXIT_OK)
