"""Styrer Chromium via Playwright: åbner siden, måler før og efter, tager skærmbilleder."""

from importlib.resources import files
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from langord.analysis import compare, parse_language, parse_snapshot
from langord.models import LanguageInfo, WidthResult

# Ventetid efter load, så lazy-loadet indhold og webfonte kan nå at komme på plads.
SETTLE_MS = 500
VIEWPORT_HEIGHT = 900


class BrowserNotInstalledError(Exception):
    """Chromium er ikke installeret til Playwright."""


class PageLoadError(Exception):
    """Siden kunne ikke åbnes (forkert adresse, timeout, ingen forbindelse)."""


def _js(name: str) -> str:
    return files("langord").joinpath("js", name).read_text(encoding="utf-8")


def _load(page: Page, url: str, timeout_ms: float) -> None:
    try:
        response = page.goto(url, wait_until="load", timeout=timeout_ms)
    except PlaywrightTimeoutError as e:
        seconds = f"{timeout_ms / 1000:.0f}"
        raise PageLoadError(f"Siden svarede ikke inden for {seconds} sekunder") from e
    except PlaywrightError as e:
        first_line = e.message.splitlines()[0] if e.message else str(e)
        raise PageLoadError(first_line) from e
    if response is not None and response.status >= 400:
        raise PageLoadError(f"Serveren svarede {response.status}")
    page.wait_for_timeout(SETTLE_MS)


def _test_width(
    page: Page,
    url: str,
    width: int,
    words: list[str],
    targets: str,
    timeout_ms: float,
    out_dir: Path | None,
) -> WidthResult:
    page.set_viewport_size({"width": width, "height": VIEWPORT_HEIGHT})
    _load(page, url, timeout_ms)  # frisk indlæsning, så teksten er original igen

    before = parse_snapshot(page.evaluate(_js("collect.js")))
    replaced = page.evaluate(_js("replace_text.js"), [targets, words])
    page.wait_for_timeout(200)
    after = parse_snapshot(page.evaluate(_js("collect.js")))
    # Hvis siden har tegnet sig selv igen (fx React), er vores tekst væk.
    text_kept = replaced == 0 or page.evaluate(
        "(ord) => ord.some((o) => document.body.innerText.includes(o))", words
    )

    findings = compare(before, after)
    screenshot = None
    if out_dir is not None:
        page.evaluate(_js("outline.js"), [f.element_id for f in findings])
        screenshot = out_dir / f"bredde-{width}.png"
        # En låst side giver et hvidt billede med full_page, så vi tager kun det synlige.
        page.screenshot(path=str(screenshot), full_page=not after.scroll_locked)

    return WidthResult(
        width=width,
        findings=findings,
        scrolled_before=before.scrolls_horizontally,
        scrolls_after=after.scrolls_horizontally,
        replaced_texts=replaced,
        text_kept=text_kept,
        scroll_locked=after.scroll_locked,
        screenshot=screenshot,
    )


def run(
    url: str,
    widths: list[int],
    words: list[str],
    targets: str,
    timeout_s: float,
    out_dir: Path | None,
) -> tuple[LanguageInfo, list[WidthResult]]:
    """Kør hele stresstesten for én URL i alle bredder."""
    timeout_ms = timeout_s * 1000
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except PlaywrightError as e:
            raise BrowserNotInstalledError(str(e)) from e
        try:
            page = browser.new_page()
            _load(page, url, timeout_ms)
            language = parse_language(page.evaluate(_js("language.js")))
            results = [
                _test_width(page, url, w, words, targets, timeout_ms, out_dir) for w in widths
            ]
        finally:
            browser.close()
    return language, results
