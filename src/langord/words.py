"""Lange, almindelige danske sammensatte ord, som sættes ind i stedet for sidens tekst."""

DEFAULT_WORDS: tuple[str, ...] = (
    "ejendomsmæglervirksomheden",
    "tilgængelighedserklæringen",
    "medarbejdertilfredshedsundersøgelse",
    "fjernvarmeforsyningsselskabet",
    "ungdomsuddannelsesvejledning",
    "boligforeningsbestyrelsen",
    "kundeserviceafdelingen",
    "arbejdsmarkedsuddannelserne",
)

# Elementer hvis tekst bliver udskiftet: det er typisk her, korte tekster møder smalle bokse.
DEFAULT_TARGETS = "h1, h2, h3, h4, h5, h6, a, button, label, th, figcaption, li, dt"
