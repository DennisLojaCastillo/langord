"""Ende-til-ende-tests: rigtig Chromium mod lokale testsider i tests/fixtures."""

import socket
from pathlib import Path

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from langord import browser
from langord.analysis import check_language
from langord.models import FindingKind
from langord.words import DEFAULT_TARGETS, DEFAULT_WORDS

FIXTURES = Path(__file__).parent / "fixtures"


def _chromium_available() -> bool:
    try:
        with sync_playwright() as p:
            p.chromium.launch().close()
        return True
    except PlaywrightError:
        return False


pytestmark = [
    pytest.mark.browser,
    pytest.mark.skipif(not _chromium_available(), reason="Chromium er ikke installeret"),
]


def run_fixture(name: str, out_dir: Path | None = None, widths: list[int] | None = None):
    return browser.run(
        url=(FIXTURES / name).resolve().as_uri(),
        widths=widths or [375],
        words=list(DEFAULT_WORDS),
        targets=DEFAULT_TARGETS,
        timeout_s=10,
        out_dir=out_dir,
    )


def test_broken_page_is_caught(tmp_path: Path) -> None:
    language, [result] = run_fixture("broken.html", out_dir=tmp_path)
    selectors = {f.selector for f in result.findings}
    assert {"h1", "h3", "a.knap"} <= selectors
    assert result.scrolls_after
    assert not result.scrolled_before
    assert len(check_language(language)) == 2
    assert result.screenshot is not None and result.screenshot.exists()


def test_robust_page_passes() -> None:
    language, results = run_fixture("ok.html", widths=[320, 768])
    assert check_language(language) == []
    assert all(not r.has_problems for r in results)


def test_hidden_text_skip_links_and_carousels_are_not_reported() -> None:
    _, [result] = run_fixture("false_positives.html")
    assert result.findings == []
    assert result.replaced_texts > 0


def test_page_that_overwrites_text_is_flagged() -> None:
    _, [result] = run_fixture("rerender.html")
    assert not result.text_kept


def test_text_cut_by_its_box_is_reported() -> None:
    # Linket ligger inden for skærmen, men boksen med overflow: hidden skærer det af.
    _, [result] = run_fixture("clipped.html")
    assert [(f.selector, f.kind) for f in result.findings] == [("a.link", FindingKind.CLIPPED)]


def test_nested_element_is_reported_once() -> None:
    # Både <a> og <b> inden i stikker ud. Det er samme problem, så kun <a> rapporteres.
    _, [result] = run_fixture("nested.html")
    assert [f.selector for f in result.findings] == ["a.knap"]


def _png_size(path: Path) -> tuple[int, int]:
    # En PNG-fil har bredde og højde som to 4-byte-tal fra byte 16 i filen.
    data = path.read_bytes()
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def test_locked_page_gets_viewport_screenshot(tmp_path: Path) -> None:
    _, [result] = run_fixture("locked.html", out_dir=tmp_path)
    assert result.scroll_locked
    assert result.screenshot is not None
    assert _png_size(result.screenshot) == (375, browser.VIEWPORT_HEIGHT)


def test_normal_page_is_not_locked() -> None:
    _, [result] = run_fixture("ok.html")
    assert not result.scroll_locked


def test_missing_file_raises_page_load_error() -> None:
    with pytest.raises(browser.PageLoadError):
        run_fixture("findes-ikke.html")


def test_slow_page_gives_danish_timeout_message() -> None:
    # En server, der tager imod forbindelsen, men aldrig svarer.
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]
        with pytest.raises(browser.PageLoadError, match="svarede ikke inden for 1 sekunder"):
            browser.run(
                url=f"http://127.0.0.1:{port}",
                widths=[375],
                words=list(DEFAULT_WORDS),
                targets=DEFAULT_TARGETS,
                timeout_s=1,
                out_dir=None,
            )
