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
SCREENSHOT_HEIGHT = 600


def show_language(issues: list[str]) -> None:
    st.header("Sprog og orddeling")
    if not issues:
        st.success("Sproget er dansk, og overskrifterne kan bryde lange ord")
    for issue in issues:
        st.error(issue)


def show_width(w: WidthResult) -> None:
    if not w.text_kept:
        st.warning("Siden overskrev den udskiftede tekst. Resultatet er usikkert.")
    if w.scroll_locked:
        st.warning(
            "Siden er låst af en pop-up (fx et cookiebanner). "
            "Skærmbilledet viser kun det synlige, og vandret scroll kan ikke altid måles."
        )
    if w.scrolls_after:
        what = "er siden bredere end skærmen" if w.scroll_locked else "kan siden scrolles vandret"
        note = " (også før udskiftning)" if w.scrolled_before else ""
        st.error(f"Med lange ord {what}{note}")
    if not w.has_problems:
        st.success("Ingen problemer")
    if w.findings:
        rows = [
            {"Element": f.selector, "Problem": f.describe(), "Tekst": f.text} for f in w.findings
        ]
        st.dataframe(rows, hide_index=True)
    if w.screenshot:
        st.caption("Siden med lange ord. Røde rammer viser fundene.")
        # Et skærmbillede af hele siden kan være over 10.000 px højt, så det får sin egen scroll.
        with st.container(height=SCREENSHOT_HEIGHT):
            st.image(str(w.screenshot))


def tab_label(w: WidthResult) -> str:
    return f"{w.width}px ({len(w.findings)})" if w.has_problems else f"{w.width}px OK"


def show_result(url: str, issues: list[str], results: list[WidthResult]) -> None:
    st.caption(f"Resultat for {url}. Tallet i fanen er antal fund.")
    show_language(issues)
    st.header("Skærmbredder")
    st.info(
        "Tallene viser, hvad der springer, når teksten skiftes ud med lange danske ord. "
        "Siden kan godt se fin ud i dag."
    )
    for tab, result in zip(st.tabs([tab_label(r) for r in results]), results, strict=True):
        with tab:
            show_width(result)


def run_test(url: str, widths: list[int]) -> str | None:
    """Kør testen, og gem resultatet i session_state. Returnerer en fejlbesked, hvis den fejler."""
    if not url or not widths:
        return "Skriv en adresse, og vælg mindst én bredde."
    try:
        url = normalize_url(url)
        if not url.startswith("file://"):
            url = precheck.check_url(url, timeout_s=TIMEOUT_S)
        language, results = browser.run(
            url=url,
            widths=widths,
            words=list(DEFAULT_WORDS),
            targets=DEFAULT_TARGETS,
            timeout_s=TIMEOUT_S,
            out_dir=Path(tempfile.mkdtemp(prefix="langord-")),
        )
    except (ValueError, precheck.PrecheckError) as e:
        return str(e)
    except browser.BrowserNotInstalledError:
        return "Chromium kunne ikke startes. Kør først: uv run playwright install chromium"
    except browser.PageLoadError as e:
        return f"Kunne ikke åbne {url}: {e}"
    st.session_state["result"] = (url, check_language(language), results)
    return None


def main() -> None:
    st.title("langord")
    st.write("Stresstest en dansk webside med lange danske ord, og se hvad der springer.")

    url = st.text_input("Adresse", placeholder="fx zrm.dk")
    widths = st.multiselect(
        "Skærmbredder (px)", MOBILE_WIDTHS + DESKTOP_WIDTHS, default=MOBILE_WIDTHS
    )
    pressed = st.button("Test", type="primary")

    # Én plads på siden, der bliver overskrevet. Så forsvinder det gamle, når en ny test starter.
    output = st.empty()
    if pressed:
        st.session_state.pop("result", None)
        with output, st.spinner("Tester siden ..."):
            error = run_test(url, widths)
        if error:
            output.error(error)

    # Streamlit kører scriptet forfra ved hver ændring. session_state husker resultatet imellem.
    if "result" in st.session_state:
        with output.container():
            show_result(*st.session_state["result"])


main()
