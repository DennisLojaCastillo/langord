"""Al vurdering ligger her, i ren Python uden browser, så den kan testes direkte.

Kerneidéen: vi måler siden FØR og EFTER teksten er skiftet ud med lange danske ord,
og rapporterer kun det, der er blevet værre. Det fjerner af sig selv de fleste falske
alarmer, fx karruseller der altid ligger uden for skærmen.
"""

from __future__ import annotations

from typing import Any

from langord.models import (
    ElementInfo,
    Finding,
    FindingKind,
    HeadingStyle,
    LanguageInfo,
    PageSnapshot,
)

# Browsere afrunder pixels forskelligt, så 1px forskel tæller ikke som en fejl.
TOLERANCE_PX = 1


def parse_snapshot(raw: dict[str, Any]) -> PageSnapshot:
    """Lav browserens rå JSON om til en PageSnapshot."""
    elements = {
        e["id"]: ElementInfo(
            id=e["id"],
            selector=e["selector"],
            text=e["text"],
            left=e["left"],
            right=e["right"],
            scroll_width=e["scrollWidth"],
            client_width=e["clientWidth"],
            hidden=e["hidden"],
            container_overflow_x=e["containerOverflowX"],
            container_left=e["containerLeft"],
            container_right=e["containerRight"],
            parent_id=e["parentId"],
        )
        for e in raw["elements"]
    }
    return PageSnapshot(
        viewport_width=raw["viewportWidth"],
        document_scroll_width=raw["documentScrollWidth"],
        elements=elements,
        html_overflow_y=raw["htmlOverflowY"],
        body_overflow_y=raw["bodyOverflowY"],
    )


def parse_language(raw: dict[str, Any]) -> LanguageInfo:
    headings = [
        HeadingStyle(h["selector"], h["hyphens"], h["overflowWrap"], h["wordBreak"])
        for h in raw["headings"]
    ]
    return LanguageInfo(lang=raw["lang"], headings=headings)


def cut_by_box(el: ElementInfo) -> bool:
    """Elementet ligger i en boks med overflow: hidden/clip, som skærer det af ved sin kant."""
    return el.container_overflow_x in ("hidden", "clip") and el.container_right is not None


def offscreen_px(el: ElementInfo, viewport_width: int) -> int:
    """Hvor mange pixels elementet stikker ud til højre over den kant, der skærer det af.

    Kanten er boksens, hvis elementet ligger i en boks med overflow: hidden, ellers skærmens.
    0 hvis det er helt inde, helt ude eller ligger i en række, man kan scrolle vandret i.
    """
    if el.left >= viewport_width:
        # Helt uden for skærmen, fx næste slide i en karrusel. Det er med vilje.
        return 0
    if el.container_overflow_x in ("auto", "scroll"):
        # Ligger i en række, man kan scrolle vandret i, fx produktkort. Det er med vilje.
        return 0
    edge = viewport_width
    if cut_by_box(el) and el.container_left is not None and el.container_right is not None:
        if el.container_right - el.container_left <= 1:
            # Boksen er usynlig med vilje, fx en overskrift kun til skærmlæsere.
            return 0
        edge = el.container_right
    if el.left >= edge:
        # Helt uden for sin boks, fx næste slide i en karrusel. Det er med vilje.
        return 0
    return max(0, round(el.right - edge))


def text_overflow_px(el: ElementInfo) -> int:
    """Hvor mange pixels teksten er bredere end elementets egen boks."""
    if el.client_width <= 0:
        # Inline-elementer har ingen boks, så målingen giver ingen mening.
        return 0
    return max(0, el.scroll_width - el.client_width)


def _is_new_or_worse(before_px: int, after_px: int) -> bool:
    return after_px > TOLERANCE_PX and after_px - before_px > TOLERANCE_PX


def compare(before: PageSnapshot, after: PageSnapshot) -> list[Finding]:
    """Find de elementer, der er sprunget efter tekstudskiftningen."""
    findings: list[Finding] = []
    for el_id, new in after.elements.items():
        old = before.elements.get(el_id)
        if old is None or new.hidden or new.right <= 0:
            # Ukendt element, bevidst skjult tekst eller flyttet ud til venstre (fx skip-links).
            continue

        off_before = offscreen_px(old, before.viewport_width)
        off_after = offscreen_px(new, after.viewport_width)
        if _is_new_or_worse(off_before, off_after):
            kind = FindingKind.CLIPPED if cut_by_box(new) else FindingKind.OFFSCREEN
            findings.append(Finding(el_id, new.selector, new.text, kind, off_after))
            continue  # ét fund pr. element er nok

        over_before = text_overflow_px(old)
        over_after = text_overflow_px(new)
        if _is_new_or_worse(over_before, over_after):
            findings.append(
                Finding(el_id, new.selector, new.text, FindingKind.TEXT_OVERFLOW, over_after)
            )

    # Et element inden i et andet, der allerede er rapporteret, er samme problem.
    reported = {f.element_id for f in findings}
    findings = [
        f for f in findings if not _has_reported_ancestor(f.element_id, reported, after.elements)
    ]
    return sorted(findings, key=lambda f: f.pixels, reverse=True)


def _has_reported_ancestor(
    el_id: int, reported: set[int], elements: dict[int, ElementInfo]
) -> bool:
    parent_id = elements[el_id].parent_id
    while parent_id is not None:
        if parent_id in reported:
            return True
        parent = elements.get(parent_id)
        parent_id = parent.parent_id if parent else None
    return False


def _can_break_words(h: HeadingStyle) -> bool:
    return (
        h.hyphens == "auto"
        or h.overflow_wrap in ("break-word", "anywhere")
        or h.word_break in ("break-word", "break-all")
    )


def check_language(info: LanguageInfo) -> list[str]:
    """Tjek de to ting, der oftest får lange danske ord til at sprænge layoutet."""
    issues: list[str] = []
    lang = info.lang.strip().lower()
    if not lang:
        issues.append('<html> mangler lang-attribut. Sæt lang="da", ellers virker orddeling ikke.')
    elif not (lang == "da" or lang.startswith("da-")):
        issues.append(
            f'<html lang="{info.lang}">: skal være "da", ellers deler browseren ikke danske ord.'
        )

    stuck = [h for h in info.headings if not _can_break_words(h)]
    if stuck:
        issues.append(
            f"{len(stuck)} af {len(info.headings)} overskrifter kan ikke bryde lange ord. "
            "Tilføj fx hyphens: auto og overflow-wrap: break-word."
        )
    return issues
