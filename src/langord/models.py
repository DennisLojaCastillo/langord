"""Datatyper der sendes mellem browser-delen, analysen og rapporten."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path


@dataclass(frozen=True)
class ElementInfo:
    """Rå målinger af ét element med tekst, som de kommer fra browseren."""

    id: int
    selector: str
    text: str
    left: float
    right: float
    scroll_width: int
    client_width: int
    hidden: bool
    container_overflow_x: str = "visible"
    container_left: float | None = None
    container_right: float | None = None
    parent_id: int | None = None


@dataclass(frozen=True)
class PageSnapshot:
    """Målinger af hele siden på ét tidspunkt."""

    viewport_width: int
    document_scroll_width: int
    elements: dict[int, ElementInfo]
    html_overflow_y: str = "visible"
    body_overflow_y: str = "visible"

    @property
    def scrolls_horizontally(self) -> bool:
        return self.document_scroll_width > self.viewport_width + 1

    @property
    def scroll_locked(self) -> bool:
        """Siden kan ikke scrolles, typisk fordi en pop-up (fx et cookiebanner) har låst den."""
        locked = ("hidden", "clip")
        return self.html_overflow_y in locked or self.body_overflow_y in locked


@dataclass(frozen=True)
class HeadingStyle:
    selector: str
    hyphens: str
    overflow_wrap: str
    word_break: str


@dataclass(frozen=True)
class LanguageInfo:
    lang: str
    headings: list[HeadingStyle]


class FindingKind(StrEnum):
    OFFSCREEN = "offscreen"
    CLIPPED = "clipped"
    TEXT_OVERFLOW = "text_overflow"


@dataclass(frozen=True)
class Finding:
    """Et element, som den danske tekst fik til at springe."""

    element_id: int
    selector: str
    text: str
    kind: FindingKind
    pixels: int

    def describe(self) -> str:
        if self.kind is FindingKind.OFFSCREEN:
            return f"stikker {self.pixels}px ud over skærmen"
        if self.kind is FindingKind.CLIPPED:
            return f"skæres {self.pixels}px af sin boks"
        return f"tekst {self.pixels}px bredere end sin boks"


@dataclass
class WidthResult:
    width: int
    findings: list[Finding]
    scrolled_before: bool
    scrolls_after: bool
    replaced_texts: int
    text_kept: bool = True
    scroll_locked: bool = False
    screenshot: Path | None = None

    @property
    def has_problems(self) -> bool:
        return bool(self.findings) or self.scrolls_after


@dataclass
class Report:
    url: str
    language_issues: list[str]
    widths: list[WidthResult] = field(default_factory=list)

    @property
    def has_problems(self) -> bool:
        return bool(self.language_issues) or any(w.has_problems for w in self.widths)
