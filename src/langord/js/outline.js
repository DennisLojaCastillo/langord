// Tegner en rød ramme om de elementer, Python har udpeget, før skærmbilledet tages.
(ids) => {
  for (const id of ids) {
    const el = document.querySelector(`[data-langord-id="${id}"]`);
    if (el) el.style.outline = "3px solid red";
  }
}
