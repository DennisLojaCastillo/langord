"""Tests af Streamlit-appen. AppTest kører appen uden browser, og browser.run er erstattet."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from langord import browser, precheck
from langord.models import Finding, FindingKind, LanguageInfo, WidthResult

APP = str(Path(__file__).parent.parent / "src" / "langord" / "app.py")


def fake_run(**kwargs) -> tuple[LanguageInfo, list[WidthResult]]:
    finding = Finding(1, "h1", "ejendomsmæglervirksomheden", FindingKind.TEXT_OVERFLOW, 120)
    return LanguageInfo("da", []), [WidthResult(375, [finding], False, False, 3)]


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(precheck, "check_url", lambda url, timeout_s: url)
    monkeypatch.setattr(browser, "run", fake_run)


def run_app_with(url: str) -> AppTest:
    """Start appen, skriv en adresse og tryk på Test."""
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.text_input[0].input(url)
    at.button[0].click().run()
    return at


def test_nothing_happens_before_the_button_is_pressed() -> None:
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert not at.error
    assert not at.dataframe


def test_empty_address_gives_danish_error() -> None:
    at = run_app_with("")
    assert "Skriv en adresse" in at.error[0].value


def test_invalid_address_gives_danish_error() -> None:
    at = run_app_with("ftp://zrm.dk")
    assert "Kun http, https og file" in at.error[0].value


def test_precheck_error_is_shown(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(url: str, timeout_s: float) -> str:
        raise precheck.PrecheckError("Serveren svarede 404 (Not Found)")

    monkeypatch.setattr(precheck, "check_url", fail)
    at = run_app_with("zrm.dk")
    assert "404" in at.error[0].value


def test_missing_chromium_is_shown(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(**kwargs) -> None:
        raise browser.BrowserNotInstalledError()

    monkeypatch.setattr(browser, "run", fail)
    at = run_app_with("zrm.dk")
    assert "playwright install chromium" in at.error[0].value


def test_findings_are_shown_in_a_table() -> None:
    at = run_app_with("zrm.dk")
    assert not at.exception
    assert not at.error
    assert [t.label for t in at.tabs] == ["375px (1)"]
    table = at.dataframe[0].value
    assert list(table["Element"]) == ["h1"]
    assert list(table["Problem"]) == ["tekst 120px bredere end sin boks"]


def test_desktop_widths_can_be_chosen_but_are_not_default() -> None:
    at = AppTest.from_file(APP, default_timeout=30).run()
    widths = at.multiselect[0]
    assert {"1024", "1280", "1440", "1920"} <= set(widths.options)
    assert widths.value == [320, 375, 768]


def test_result_stays_when_widths_are_changed() -> None:
    # Streamlit kører hele scriptet igen, når et felt ændres. Resultatet ligger i session_state.
    at = run_app_with("zrm.dk")
    at.multiselect[0].select(1280).run()
    assert len(at.dataframe) == 1
    assert "https://zrm.dk" in at.caption[0].value


def test_failed_test_removes_the_old_result(monkeypatch: pytest.MonkeyPatch) -> None:
    at = run_app_with("zrm.dk")

    def fail(**kwargs) -> None:
        raise browser.PageLoadError("Siden svarede ikke inden for 30 sekunder")

    monkeypatch.setattr(browser, "run", fail)
    at.button[0].click().run()
    assert "svarede ikke" in at.error[0].value
    assert not at.dataframe


def test_width_without_problems_is_marked_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    def run_ok(**kwargs) -> tuple[LanguageInfo, list[WidthResult]]:
        return LanguageInfo("da", []), [WidthResult(768, [], False, False, 3)]

    monkeypatch.setattr(browser, "run", run_ok)
    at = run_app_with("zrm.dk")
    assert [t.label for t in at.tabs] == ["768px OK"]


def test_result_explains_that_it_is_a_stress_test() -> None:
    at = run_app_with("zrm.dk")
    assert "Siden kan godt se fin ud i dag" in at.info[0].value


@pytest.mark.parametrize(
    ("scrolled_before", "expected"),
    [
        (False, "Med lange ord kan siden scrolles vandret"),
        (True, "Med lange ord kan siden scrolles vandret (også før udskiftning)"),
    ],
)
def test_scroll_message_tells_if_the_page_scrolled_before(
    monkeypatch: pytest.MonkeyPatch, scrolled_before: bool, expected: str
) -> None:
    def run_scrolling(**kwargs) -> tuple[LanguageInfo, list[WidthResult]]:
        return LanguageInfo("da", []), [WidthResult(320, [], scrolled_before, True, 3)]

    monkeypatch.setattr(browser, "run", run_scrolling)
    at = run_app_with("zrm.dk")
    assert at.error[0].value == expected
