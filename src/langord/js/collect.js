// Samler rå målinger af alle elementer, der selv indeholder tekst.
// Her træffes ingen beslutninger: det gør Python (analysis.py).
() => {
  if (window.__langordNextId === undefined) window.__langordNextId = 0;

  const describe = (el) => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += "#" + el.id;
    if (el.classList.length) s += "." + [...el.classList].slice(0, 2).join(".");
    return s;
  };

  // Nærmeste forælder med overflow-x, der ikke er "visible" (fx en produktrække eller et kort):
  // dens overflow-x og kanter.
  const container = (el) => {
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      const value = getComputedStyle(a).overflowX;
      if (value !== "visible") {
        const r = a.getBoundingClientRect();
        return { overflowX: value, left: r.left, right: r.right };
      }
    }
    return { overflowX: "visible", left: null, right: null };
  };

  const elements = [];
  for (const el of document.body.querySelectorAll("*")) {
    const hasOwnText = [...el.childNodes].some(
      (n) => n.nodeType === Node.TEXT_NODE && n.textContent.trim()
    );
    if (!hasOwnText) continue;

    // Fast id, så samme element kan genkendes før og efter tekstudskiftningen.
    if (!el.dataset.langordId) el.dataset.langordId = String(window.__langordNextId++);

    // Nærmeste forælder, der også måles. Forældre kommer før børn i løkken, så den har et id.
    const parent = el.parentElement && el.parentElement.closest("[data-langord-id]");

    const box = container(el);
    const rect = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    const hidden =
      style.display === "none" ||
      style.visibility === "hidden" ||
      Number(style.opacity) === 0 ||
      rect.width <= 1 ||
      rect.height <= 1 ||
      style.clipPath.startsWith("inset(50%") ||
      (style.clip !== "" && style.clip !== "auto");

    elements.push({
      id: Number(el.dataset.langordId),
      selector: describe(el),
      text: el.textContent.trim().replace(/\s+/g, " ").slice(0, 60),
      left: rect.left,
      right: rect.right,
      scrollWidth: el.scrollWidth,
      clientWidth: el.clientWidth,
      hidden: hidden,
      containerOverflowX: box.overflowX,
      containerLeft: box.left,
      containerRight: box.right,
      parentId: parent ? Number(parent.dataset.langordId) : null,
    });
  }

  return {
    viewportWidth: document.documentElement.clientWidth,
    documentScrollWidth: document.documentElement.scrollWidth,
    // Pop-ups som cookiebannere låser ofte siden med overflow: hidden.
    htmlOverflowY: getComputedStyle(document.documentElement).overflowY,
    bodyOverflowY: getComputedStyle(document.body).overflowY,
    elements: elements,
  };
}
