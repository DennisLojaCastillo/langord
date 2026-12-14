// Læser sidens sprog og de CSS-værdier, der afgør om overskrifter kan bryde lange ord.
() => ({
  lang: document.documentElement.getAttribute("lang") || "",
  headings: [...document.querySelectorAll("h1, h2, h3")].slice(0, 50).map((h) => {
    const s = getComputedStyle(h);
    return {
      selector: h.tagName.toLowerCase(),
      hyphens: s.hyphens || s.webkitHyphens || "",
      overflowWrap: s.overflowWrap || "",
      wordBreak: s.wordBreak || "",
    };
  }),
})
