"""Tests af analysen. Kører uden browser: vi bygger målingerne i hånden."""

from dataclasses import replace

from langord.analysis import (
    check_language,
    compare,
    offscreen_px,
    parse_language,
    parse_snapshot,
    text_overflow_px,
)
from langord.models import ElementInfo, FindingKind, HeadingStyle, LanguageInfo, PageSnapshot

VW = 375


def el(
    id: int = 1,
    left: float = 16,
    right: float = 359,
    scroll_width: int = 343,
    client_width: int = 343,
    hidden: bool = False,
) -> ElementInfo:
    return ElementInfo(id, "h1", "tekst", left, right, scroll_width, client_width, hidden)


def snap(*elements: ElementInfo, scroll_width: int = VW) -> PageSnapshot:
    return PageSnapshot(VW, scroll_width, {e.id: e for e in elements})


# offscreen_px og text_overflow_px


def test_offscreen_px_counts_part_outside_viewport() -> None:
    assert offscreen_px(el(right=400), VW) == 25


def test_offscreen_px_ignores_element_fully_outside() -> None:
    # Fx næste slide i en karrusel, der venter til højre.
    assert offscreen_px(el(left=400, right=700), VW) == 0


def test_offscreen_px_ignores_element_in_horizontal_scroller() -> None:
    # Fx et produktkort i en række med overflow-x: auto. Brugeren kan scrolle hen til det.
    card = ElementInfo(1, "a.kort", "tekst", 16, 400, 384, 384, False, "auto")
    assert offscreen_px(card, VW) == 0


def test_offscreen_px_still_counts_element_cut_by_overflow_hidden() -> None:
    # overflow: hidden skærer teksten væk, så brugeren kan ikke se den. Det er en fejl.
    card = ElementInfo(1, "a.kort", "tekst", 16, 400, 384, 384, False, "hidden")
    assert offscreen_px(card, VW) == 25


def test_text_overflow_px_ignores_inline_elements() -> None:
    assert text_overflow_px(el(scroll_width=500, client_width=0)) == 0


# compare


def test_new_text_overflow_is_reported() -> None:
    findings = compare(snap(el()), snap(el(scroll_width=600)))
    assert len(findings) == 1
    assert findings[0].kind is FindingKind.TEXT_OVERFLOW
    assert findings[0].pixels == 257


def test_new_offscreen_is_reported() -> None:
    findings = compare(snap(el()), snap(el(right=500)))
    assert [f.kind for f in findings] == [FindingKind.OFFSCREEN]
    assert findings[0].pixels == 125


def test_child_of_reported_element_is_not_reported_again() -> None:
    # <a> med <b> indeni: begge stikker ud, men kun <a> rapporteres.
    parent_before, parent_after = el(id=1), el(id=1, right=500)
    child_before = replace(el(id=2), parent_id=1)
    child_after = replace(el(id=2, right=450), parent_id=1)
    findings = compare(snap(parent_before, child_before), snap(parent_after, child_after))
    assert [f.element_id for f in findings] == [1]


def test_grandchild_is_filtered_through_unreported_parent() -> None:
    # 1 > 2 > 3, hvor 1 og 3 springer, men 2 ikke gør. 3 er stadig samme problem som 1.
    before = snap(el(id=1), replace(el(id=2), parent_id=1), replace(el(id=3), parent_id=2))
    after = snap(
        el(id=1, right=500),
        replace(el(id=2), parent_id=1),
        replace(el(id=3, right=450), parent_id=2),
    )
    assert [f.element_id for f in compare(before, after)] == [1]


def test_child_is_reported_when_parent_is_fine() -> None:
    before = snap(el(id=1), replace(el(id=2), parent_id=1))
    after = snap(el(id=1), replace(el(id=2, right=450), parent_id=1))
    assert [f.element_id for f in compare(before, after)] == [2]


def test_unchanged_problem_is_not_reported() -> None:
    # Var allerede for bredt før udskiftningen, fx en karrusel-slide der stikker ud.
    findings = compare(snap(el(right=500)), snap(el(right=500)))
    assert findings == []


def test_problem_that_got_worse_is_reported() -> None:
    findings = compare(snap(el(right=400)), snap(el(right=500)))
    assert len(findings) == 1


def test_one_pixel_difference_is_tolerated() -> None:
    assert compare(snap(el()), snap(el(scroll_width=344))) == []
    assert len(compare(snap(el()), snap(el(scroll_width=345)))) == 1


def test_hidden_elements_are_skipped() -> None:
    assert compare(snap(el()), snap(el(scroll_width=600, hidden=True))) == []


def test_elements_moved_out_to_the_left_are_skipped() -> None:
    # Skip-links ligger typisk på left: -9999px.
    assert compare(snap(el()), snap(el(left=-9999, right=-9000, scroll_width=900))) == []


def test_element_only_in_after_is_skipped() -> None:
    assert compare(snap(), snap(el(scroll_width=900))) == []


def test_findings_are_sorted_worst_first() -> None:
    before = snap(el(1), el(2))
    after = snap(el(1, scroll_width=400), el(2, scroll_width=900))
    assert [f.element_id for f in compare(before, after)] == [2, 1]


def test_scrolls_horizontally_uses_tolerance() -> None:
    assert not snap(scroll_width=VW + 1).scrolls_horizontally
    assert snap(scroll_width=VW + 2).scrolls_horizontally


def test_normal_page_is_not_scroll_locked() -> None:
    assert not snap().scroll_locked


def test_overflow_hidden_on_html_or_body_locks_the_page() -> None:
    # Cookiebannere låser typisk siden med overflow: hidden på <html> eller <body>.
    assert PageSnapshot(VW, VW, {}, html_overflow_y="hidden").scroll_locked
    assert PageSnapshot(VW, VW, {}, body_overflow_y="clip").scroll_locked


def test_overflow_auto_does_not_lock_the_page() -> None:
    page = PageSnapshot(VW, VW, {}, html_overflow_y="auto", body_overflow_y="scroll")
    assert not page.scroll_locked


# check_language


def _lang(lang: str, *headings: HeadingStyle) -> LanguageInfo:
    return LanguageInfo(lang, list(headings))


GOOD = HeadingStyle("h1", "auto", "break-word", "normal")
BAD = HeadingStyle("h2", "manual", "normal", "normal")


def test_danish_with_breakable_headings_has_no_issues() -> None:
    assert check_language(_lang("da", GOOD)) == []


def test_da_dk_counts_as_danish() -> None:
    assert check_language(_lang("da-DK", GOOD)) == []


def test_missing_lang_is_an_issue() -> None:
    assert "mangler lang" in check_language(_lang("", GOOD))[0]


def test_wrong_lang_is_an_issue() -> None:
    issues = check_language(_lang("en", GOOD))
    assert len(issues) == 1
    assert 'lang="en"' in issues[0]


def test_dan_is_not_danish() -> None:
    # Kun "da" eller "da-XX" er dansk. "dan..." må ikke snige sig igennem.
    assert len(check_language(_lang("dan", GOOD))) == 1


def test_headings_that_cannot_break_are_counted() -> None:
    issues = check_language(_lang("da", GOOD, BAD, BAD))
    assert issues == [
        "2 af 3 overskrifter kan ikke bryde lange ord. "
        "Tilføj fx hyphens: auto og overflow-wrap: break-word."
    ]


def test_word_break_alone_is_enough() -> None:
    assert check_language(_lang("da", HeadingStyle("h1", "manual", "normal", "break-all"))) == []


# parse


def test_parse_snapshot_maps_browser_json() -> None:
    raw = {
        "viewportWidth": 375,
        "documentScrollWidth": 400,
        "htmlOverflowY": "visible",
        "bodyOverflowY": "hidden",
        "elements": [
            {
                "id": 7,
                "selector": "a.knap",
                "text": "Book",
                "left": 1.5,
                "right": 300.0,
                "scrollWidth": 10,
                "clientWidth": 0,
                "hidden": False,
                "containerOverflowX": "auto",
                "parentId": 3,
            }
        ],
    }
    s = parse_snapshot(raw)
    assert s.viewport_width == 375
    assert s.scrolls_horizontally
    assert s.scroll_locked
    assert s.elements[7].selector == "a.knap"
    assert s.elements[7].container_overflow_x == "auto"
    assert s.elements[7].parent_id == 3


def test_parse_language_maps_browser_json() -> None:
    raw = {
        "lang": "da",
        "headings": [
            {"selector": "h1", "hyphens": "auto", "overflowWrap": "normal", "wordBreak": "normal"}
        ],
    }
    assert parse_language(raw) == LanguageInfo(
        "da", [HeadingStyle("h1", "auto", "normal", "normal")]
    )
