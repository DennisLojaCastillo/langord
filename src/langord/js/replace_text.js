// Skifter hvert ord på 4+ bogstaver ud med et langt dansk ord.
// Kun tekstnoder ændres, så sidens HTML-struktur og CSS bliver som før.
([selector, words]) => {
  let i = 0;
  let replaced = 0;
  for (const el of document.querySelectorAll(selector)) {
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      if (!node.textContent.trim()) continue;
      node.textContent = node.textContent.replace(/\p{L}{4,}/gu, () => words[i++ % words.length]);
      replaced++;
    }
  }
  return replaced;
}
