"""Tests af kommandolinjen. Browseren erstattes med en falsk, så testene er hurtige."""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from langord import browser, cli, config, precheck
from langord.models import Finding, FindingKind, LanguageInfo, WidthResult

runner = CliRunner()
DANISH = LanguageInfo("da", [])


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    # Forhåndstjekket må ikke gå på nettet i CLI-testene. Adressen sendes uændret videre.
    monkeypatch.setattr(precheck, "check_url", lambda url, timeout_s: url)
    # En langord.toml eller LANGORD_-variabel på maskinen må ikke påvirke testene.
    monkeypatch.setattr(config, "load_settings", lambda: config.Settings())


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


def test_precheck_error_exits_with_2_before_browser(monkeypatch: pytest.MonkeyPatch) -> None:
    def _fail(url: str, timeout_s: float) -> str:
        raise precheck.PrecheckError("Serveren svarede 404 (Not Found)")

    def _browser(**kwargs):
        raise AssertionError("browseren må ikke starte, når forhåndstjekket fejler")

    monkeypatch.setattr(precheck, "check_url", _fail)
    monkeypatch.setattr(browser, "run", _browser)
    result = runner.invoke(cli.app, ["zrm.dk/findes-ikke"])
    assert result.exit_code == cli.EXIT_ERROR
    assert "Serveren svarede 404 (Not Found)" in result.output


def test_redirect_is_shown_and_final_url_is_tested(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = {}

    def _run(**kwargs):
        seen.update(kwargs)
        return DANISH, []

    monkeypatch.setattr(precheck, "check_url", lambda url, timeout_s: "https://www.zrm.dk/")
    monkeypatch.setattr(browser, "run", _run)
    result = runner.invoke(cli.app, ["zrm.dk", "--no-screenshots"])
    assert "Omdirigeret til https://www.zrm.dk/" in result.output
    assert seen["url"] == "https://www.zrm.dk/"


def test_file_urls_skip_precheck(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def _fail(url: str, timeout_s: float) -> str:
        raise AssertionError("file:// skal ikke forhåndstjekkes")

    monkeypatch.setattr(precheck, "check_url", _fail)
    monkeypatch.setattr(browser, "run", fake_run(DANISH, []))
    result = runner.invoke(cli.app, [f"file://{tmp_path}/side.html", "--no-screenshots"])
    assert result.exit_code == cli.EXIT_OK


def test_config_error_exits_with_2(monkeypatch: pytest.MonkeyPatch) -> None:
    def _fail() -> config.Settings:
        raise config.ConfigError("Indstillingen 'timeout' skal være mindst 1")

    monkeypatch.setattr(config, "load_settings", _fail)
    result = runner.invoke(cli.app, ["zrm.dk"])
    assert result.exit_code == cli.EXIT_ERROR
    assert "Indstillingen 'timeout' skal være mindst 1" in result.output


def test_config_values_are_used(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    seen = {}

    def _run(**kwargs):
        seen.update(kwargs)
        return DANISH, []

    settings = config.Settings(widths=[400], timeout=12, out=tmp_path)
    monkeypatch.setattr(config, "load_settings", lambda: settings)
    monkeypatch.setattr(browser, "run", _run)
    runner.invoke(cli.app, ["zrm.dk"])
    assert seen["widths"] == [400]
    assert seen["timeout_s"] == 12
    assert seen["out_dir"] == tmp_path


def test_flags_beat_config(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    seen = {}

    def _run(**kwargs):
        seen.update(kwargs)
        return DANISH, []

    settings = config.Settings(widths=[400], timeout=12)
    monkeypatch.setattr(config, "load_settings", lambda: settings)
    monkeypatch.setattr(browser, "run", _run)
    runner.invoke(cli.app, ["zrm.dk", "-w", "320", "--timeout", "5", "-o", str(tmp_path)])
    assert seen["widths"] == [320]
    assert seen["timeout_s"] == 5
    assert seen["out_dir"] == tmp_path


def test_locked_and_wider_page_is_not_called_scrollable(monkeypatch: pytest.MonkeyPatch) -> None:
    # Fx dr.dk: et cookiebanner låser siden, og vores lange tekst gør siden bredere.
    locked_wide = WidthResult(
        375, [], scrolled_before=False, scrolls_after=True, replaced_texts=5, scroll_locked=True
    )
    monkeypatch.setattr(browser, "run", fake_run(DANISH, [locked_wide]))
    result = runner.invoke(cli.app, ["dr.dk", "--no-screenshots"])
    assert "Siden er bredere end skærmen" in result.output
    assert "kan scrolles vandret" not in result.output
    assert "vandret scroll kan ikke altid måles" in result.output
