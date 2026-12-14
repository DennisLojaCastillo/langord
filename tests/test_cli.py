"""Tests af kommandolinjen. Browseren erstattes med en falsk, så testene er hurtige."""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from langord import browser, cli
from langord.models import Finding, FindingKind, LanguageInfo, WidthResult

runner = CliRunner()
DANISH = LanguageInfo("da", [])


def fake_run(language: LanguageInfo, results: list[WidthResult]):
    def _run(**kwargs):
        return language, results

    return _run


def test_normalize_url_adds_https() -> None:
    assert cli.normalize_url("zrm.dk") == "https://zrm.dk"


def test_normalize_url_keeps_file_urls() -> None:
    assert cli.normalize_url("file:///tmp/a.html") == "file:///tmp/a.html"


@pytest.mark.parametrize("url", ["ftp://zrm.dk", "javascript://x", "https://"])
def test_normalize_url_rejects_bad_urls(url: str) -> None:
    with pytest.raises(ValueError):
        cli.normalize_url(url)


def test_bad_width_exits_with_2() -> None:
    result = runner.invoke(cli.app, ["zrm.dk", "--width", "50"])
    assert result.exit_code == cli.EXIT_ERROR
    assert "Bredder skal være mellem" in result.output


def test_bad_scheme_exits_with_2() -> None:
    result = runner.invoke(cli.app, ["ftp://zrm.dk"])
    assert result.exit_code == cli.EXIT_ERROR


def test_page_load_error_exits_with_2(monkeypatch: pytest.MonkeyPatch) -> None:
    def _fail(**kwargs):
        raise browser.PageLoadError("net::ERR_NAME_NOT_RESOLVED")

    monkeypatch.setattr(browser, "run", _fail)
    result = runner.invoke(cli.app, ["findes-ikke.invalid"])
    assert result.exit_code == cli.EXIT_ERROR
    assert "Kunne ikke åbne" in result.output


def test_missing_chromium_exits_with_2_and_explains(monkeypatch: pytest.MonkeyPatch) -> None:
    def _fail(**kwargs):
        raise browser.BrowserNotInstalledError("no executable")

    monkeypatch.setattr(browser, "run", _fail)
    result = runner.invoke(cli.app, ["zrm.dk"])
    assert result.exit_code == cli.EXIT_ERROR
    assert "playwright install chromium" in result.output


def test_clean_page_exits_with_0(monkeypatch: pytest.MonkeyPatch) -> None:
    ok = WidthResult(375, [], scrolled_before=False, scrolls_after=False, replaced_texts=10)
    monkeypatch.setattr(browser, "run", fake_run(DANISH, [ok]))
    result = runner.invoke(cli.app, ["zrm.dk", "--no-screenshots"])
    assert result.exit_code == cli.EXIT_OK
    assert "375px  OK" in result.output


def test_findings_exit_with_1(monkeypatch: pytest.MonkeyPatch) -> None:
    finding = Finding(1, "h1", "tekst", FindingKind.TEXT_OVERFLOW, 120)
    bad = WidthResult(375, [finding], scrolled_before=False, scrolls_after=False, replaced_texts=3)
    monkeypatch.setattr(browser, "run", fake_run(DANISH, [bad]))
    result = runner.invoke(cli.app, ["zrm.dk", "--no-screenshots"])
    assert result.exit_code == cli.EXIT_PROBLEMS
    assert "tekst 120px bredere end sin boks" in result.output


def test_locked_page_shows_warning(monkeypatch: pytest.MonkeyPatch) -> None:
    locked = WidthResult(
        375, [], scrolled_before=False, scrolls_after=False, replaced_texts=2, scroll_locked=True
    )
    monkeypatch.setattr(browser, "run", fake_run(DANISH, [locked]))
    result = runner.invoke(cli.app, ["zrm.dk", "--no-screenshots"])
    assert result.exit_code == cli.EXIT_OK  # en låst side er en advarsel, ikke en fejl
    assert "Siden er låst af en pop-up" in result.output


def test_json_output(monkeypatch: pytest.MonkeyPatch) -> None:
    ok = WidthResult(320, [], scrolled_before=False, scrolls_after=False, replaced_texts=1)
    monkeypatch.setattr(browser, "run", fake_run(LanguageInfo("en", []), [ok]))
    result = runner.invoke(cli.app, ["zrm.dk", "--json", "--no-screenshots"])
    assert result.exit_code == cli.EXIT_PROBLEMS  # forkert sprog tæller som fejl
    assert '"has_problems": true' in result.output


def test_widths_and_out_dir_are_passed_on(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    seen = {}

    def _run(**kwargs):
        seen.update(kwargs)
        return DANISH, []

    monkeypatch.setattr(browser, "run", _run)
    runner.invoke(cli.app, ["zrm.dk", "-w", "320", "-w", "1024", "-o", str(tmp_path)])
    assert seen["widths"] == [320, 1024]
    assert seen["out_dir"] == tmp_path
    assert seen["url"] == "https://zrm.dk"
