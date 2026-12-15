"""Gør en Report til tekst til terminalen eller JSON til CI."""

from typing import Any

from langord.models import Report

MAX_FINDINGS_SHOWN = 10


def render_text(report: Report) -> str:
    lines = [f"Side: {report.url}", "", "Sprog og orddeling"]
    if report.language_issues:
        lines += [f"  FEJL  {issue}" for issue in report.language_issues]
    else:
        lines.append("  OK    Sproget er dansk, og overskrifterne kan bryde lange ord")

    for w in report.widths:
        status = "FEJL" if w.has_problems else "OK"
        where = f"  ({w.screenshot})" if w.screenshot else ""
        lines += ["", f"{w.width}px  {status}{where}"]
        if not w.text_kept:
            lines.append(
                "  ADVARSEL  Siden overskrev den udskiftede tekst. Resultatet er usikkert."
            )
        if w.scroll_locked:
            lines.append(
                "  ADVARSEL  Siden er låst af en pop-up (fx et cookiebanner). "
                "Skærmbilledet viser kun det synlige, og vandret scroll kan ikke altid måles."
            )
        if w.scrolls_after:
            note = " (også før udskiftning)" if w.scrolled_before else ""
            # En låst side kan ikke scrolles, men den kan stadig være blevet for bred.
            what = "er bredere end skærmen" if w.scroll_locked else "kan scrolles vandret"
            lines.append(f"  Siden {what}{note}")
        for f in w.findings[:MAX_FINDINGS_SHOWN]:
            lines.append(f'  {f.selector:<32} {f.describe()}  "{f.text[:40]}"')
        if len(w.findings) > MAX_FINDINGS_SHOWN:
            lines.append(f"  ... og {len(w.findings) - MAX_FINDINGS_SHOWN} mere")

    total = sum(len(w.findings) for w in report.widths)
    lines += ["", f"I alt: {total} elementer sprang, {len(report.language_issues)} sprogfejl."]
    return "\n".join(lines)


def to_dict(report: Report) -> dict[str, Any]:
    return {
        "url": report.url,
        "has_problems": report.has_problems,
        "language_issues": report.language_issues,
        "widths": [
            {
                "width": w.width,
                "scrolls_after": w.scrolls_after,
                "scrolled_before": w.scrolled_before,
                "text_kept": w.text_kept,
                "scroll_locked": w.scroll_locked,
                "screenshot": str(w.screenshot) if w.screenshot else None,
                "findings": [
                    {
                        "selector": f.selector,
                        "kind": f.kind.value,
                        "pixels": f.pixels,
                        "text": f.text,
                    }
                    for f in w.findings
                ],
            }
            for w in report.widths
        ],
    }
