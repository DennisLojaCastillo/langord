"""Streamlit-app: kør langord i browseren i stedet for i terminalen.

Start med: uv run streamlit run src/langord/app.py

Appen genbruger de samme dele som kommandolinjen. Kun visningen er ny.
"""

import tempfile
from pathlib import Path

import streamlit as st

from langord import browser, precheck
from langord.analysis import check_language
from langord.cli import normalize_url
from langord.models import WidthResult
from langord.words import DEFAULT_TARGETS, DEFAULT_WORDS

MOBILE_WIDTHS = [320, 375, 768]
# Almindelige skærme: lille laptop, laptop, stor laptop og Full HD.
DESKTOP_WIDTHS = [1024, 1280, 1440, 1920]
TIMEOUT_S = 30


def show_language(issues: list[str]) -> None:
    st.header("Sprog og orddeling")
    if not issues:
        st.success("Sproget er dansk, og overskrifterne kan bryde lange ord")
    for issue in issues:
        st.error(issue)


def show_width(w: WidthResult) -> None:
    st.header(f"{w.width}px")
    if not w.text_kept:
        st.warning("Siden overskrev den udskiftede tekst. Resultatet er usikkert.")
    if w.scroll_locked:
        st.warning(
            "Siden er låst af en pop-up (fx et cookiebanner). "
            "Skærmbilledet viser kun det synlige, og vandret scroll kan ikke altid måles."
        )
    if w.scrolls_after:
        what = "er bredere end skærmen" if w.scroll_locked else "kan scrolles vandret"
        st.error(f"Siden {what}")
    if not w.has_problems:
        st.success("Ingen problemer")
    if w.findings:
        rows = [
            {"Element": f.selector, "Problem": f.describe(), "Tekst": f.text} for f in w.findings
        ]
        st.dataframe(rows, hide_index=True)
    if w.screenshot:
        st.image(str(w.screenshot))


def main() -> None:
    st.title("langord")
    st.write("Stresstest en dansk webside med lange danske ord, og se hvad der springer.")

    url = st.text_input("Adresse", placeholder="fx zrm.dk")
    widths = st.multiselect(
        "Skærmbredder (px)", MOBILE_WIDTHS + DESKTOP_WIDTHS, default=MOBILE_WIDTHS
    )
    if not st.button("Test", type="primary"):
        return
    if not url or not widths:
        st.error("Skriv en adresse, og vælg mindst én bredde.")
        return

    try:
        url = normalize_url(url)
        if not url.startswith("file://"):
            url = precheck.check_url(url, timeout_s=TIMEOUT_S)
        with st.spinner(f"Tester {url} ..."):
            language, results = browser.run(
                url=url,
                widths=widths,
                words=list(DEFAULT_WORDS),
                targets=DEFAULT_TARGETS,
                timeout_s=TIMEOUT_S,
                out_dir=Path(tempfile.mkdtemp(prefix="langord-")),
            )
    except (ValueError, precheck.PrecheckError) as e:
        st.error(str(e))
        return
    except browser.BrowserNotInstalledError:
        st.error("Chromium kunne ikke startes. Kør først: uv run playwright install chromium")
        return
    except browser.PageLoadError as e:
        st.error(f"Kunne ikke åbne {url}: {e}")
        return

    show_language(check_language(language))
    for result in results:
        show_width(result)


main()
