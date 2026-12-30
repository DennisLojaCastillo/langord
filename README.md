# langord

Stresstest af danske websider. `langord` åbner en side i flere skærmbredder, skifter teksten i overskrifter, knapper og links ud med lange danske ord som *ejendomsmæglervirksomheden* og *tilgængelighedserklæringen*, og viser præcis hvilke elementer der springer.

## Hvorfor

Designs bliver lavet med korte, pæne tekster. Når det rigtige danske indhold kommer ind, sprænger lange sammensatte ord mobilvisningen: overskrifter løber ud over kanten, knapper skubber siden i bredden, og tekst fra ét kort løber ind over det næste.

Der findes værktøjer, der finder layoutfejl på en side, og værktøjer til pseudo-lokalisering, der gør engelsk tekst længere. `langord` er lavet til danske sider:

- Det virker på enhver URL (WordPress, Blazor, React, statisk HTML) uden adgang til kildekoden.
- Det bruger rigtige lange danske ord, ikke kunstigt forlænget engelsk.
- Det tjekker de to typisk danske fejl: manglende `lang="da"` (så browseren ikke kan dele danske ord) og overskrifter uden `hyphens: auto` eller `overflow-wrap: break-word`.
- Det er deterministisk og giver en exit code, så det kan køre i CI før hver udgivelse.

## Installation

Kræver [uv](https://docs.astral.sh/uv/) og Python 3.12 eller nyere.

```bash
git clone https://github.com/DennisLojaCastillo/langord.git
cd langord
uv sync
uv run playwright install chromium
```

Det sidste trin henter den browser, Playwright styrer. Det skal kun gøres én gang.

## Brug

```bash
uv run langord zrm.dk
uv run langord https://example.dk --width 320 --width 1024
uv run langord example.dk --out rapport --timeout 60
uv run langord example.dk --json --no-screenshots
```

| Valg | Betydning | Standard |
|---|---|---|
| `--width`, `-w` | Skærmbredde i px (200 til 3840). Kan gentages. | 320, 375, 768 |
| `--out`, `-o` | Mappe til skærmbilleder med fejlene markeret med rødt | `langord-rapport` |
| `--no-screenshots` | Tag ingen skærmbilleder | |
| `--timeout` | Sekunder før en side opgives | 30 |
| `--json` | Skriv resultatet som JSON i stedet for tekst | |

Uden `https://` foran antages det. Lokale filer kan testes med `file:///sti/til/side.html`.

### I browseren (Streamlit)

```bash
uv run streamlit run src/langord/app.py
```

Åbner en side, hvor man skriver adressen, vælger bredder og trykker *Test*. Resultatet vises med sprogtjek og en fane for hver bredde med antal fund, tabel og skærmbillede. Det bliver stående, til en ny test startes.

### Konfiguration

Faste indstillinger kan gemmes i `langord.toml` i den mappe, hvor `langord` køres:

```toml
widths = [320, 768, 1280]
timeout = 60
out = "rapporter"
```

De samme indstillinger kan sættes med miljøvariabler, fx i CI: `LANGORD_WIDTHS="320,768"`, `LANGORD_TIMEOUT=60` og `LANGORD_OUT=rapporter`.

Rækkefølgen er: flag på kommandolinjen, så miljøvariabel, så `langord.toml`, så standardværdien. Pydantic tjekker værdierne, så en forkert type eller en ukendt nøgle giver en dansk fejlbesked og exit code 2.

### Exit codes

| Kode | Betydning |
|---|---|
| 0 | Ingen problemer |
| 1 | Elementer sprang, eller sproget/orddelingen er ikke sat op |
| 2 | Fejl: ugyldig adresse eller bredde, siden kunne ikke åbnes, eller Chromium mangler |

### Eksempel

```
375px  FEJL  (langord-rapport/bredde-375.png)
  Siden kan scrolles vandret
  a.knap                           stikker 361px ud over skærmen  "kundeserviceafdelingen en arbejdsmarkeds"
  h1                               tekst 280px bredere end sin boks  "ejendomsmæglervirksomheden din nye tilgæ"
```

## Sådan virker det

Først tjekker `langord` adressen med httpx: svarer serveren, følges omdirigeringer, og er det en webside (HTML)? Fejler det, stopper `langord` med en dansk besked og exit code 2, før browseren startes. Lokale `file://`-sider springer tjekket over.

Derefter, for hver bredde:

1. Siden indlæses frisk, og alle elementer med tekst måles (position, bredde, om de er skjulte).
2. Hvert ord på fire eller flere bogstaver i overskrifter, links, knapper osv. skiftes ud med et langt dansk ord.
3. Siden måles igen.
4. Python sammenligner før og efter og rapporterer kun det, der er **blevet værre**.

Sammenligningen er det vigtigste designvalg. Mange ting ligger med vilje uden for skærmen, fx slides i en karrusel. De var der også før udskiftningen og bliver derfor ikke rapporteret. Tekst, der kun er til skærmlæsere, og skip-links, der ligger uden for skærmen, springes også over.

### Opbygning

```
src/langord/
  cli.py        Kommandolinjen (typer): argumenter, fejlbeskeder, exit codes
  app.py        Streamlit-app: samme test i browseren, genbruger de andre moduler
  config.py     Indstillinger fra langord.toml og miljøvariabler, tjekket med Pydantic
  precheck.py   Forhåndstjek af adressen med httpx: status, omdirigering, content-type, timeout
  browser.py    Styrer Chromium med Playwright: indlæser, måler, tager skærmbilleder
  analysis.py   Al vurdering i ren Python: før/efter-sammenligning og sprogtjek
  report.py     Tekst til terminalen og JSON
  models.py     Datatyperne, der sendes mellem delene
  words.py      De lange danske ord og hvilke elementer der ændres
  js/           Små JavaScript-funktioner, der kører inde i siden og kun samler data
```

JavaScript'en træffer ingen beslutninger. Den samler rå målinger og sender dem til Python, så al logik kan testes uden en browser.

## Begrænsninger

- Sider, der hele tiden tegner sig selv igen (nogle React- og Blazor-apps), kan overskrive den udskiftede tekst. Så skriver `langord` en advarsel om, at resultatet er usikkert.
- Cookiebannere og pop-ups bliver ikke lukket og kan dække dele af siden på skærmbillederne. Deres knapper og tekst testes som resten af siden, så de kan stå blandt fundene. Det er med vilje, for brugeren ser dem også. Låser en pop-up siden, så den ikke kan scrolles, tager `langord` kun et skærmbillede af det synlige og skriver en advarsel.
- Sider bag login understøttes ikke.
- Elementer, der helt er skubbet ud af skærmen til højre, tolkes som bevidst skjulte (fx karrusel-slides) og rapporteres ikke.

## Udvikling

```bash
uv run pytest                 # alle tests (browsertests springes over uden Chromium)
uv run pytest -m "not browser"  # kun de hurtige tests uden browser
uv run ruff check .
uv run ruff format --check .
uv run pyright                # tjekker type hints uden at køre koden
```

Testsiderne i `tests/fixtures/` dækker en side med fejl, en robust side, ting der ligner fejl men ikke er det (skjult tekst, skip-link, karrusel), en side der overskriver teksten, en side låst af en pop-up, elementer inden i hinanden og tekst, der skæres af en boks.

GitHub Actions kører `ruff`, `pyright` og `pytest` (med Chromium) ved hver pull request.

## Historik og brug af AI

`langord` er lavet som eksamensprojekt i valgfaget Python på Datamatikeruddannelsen, EK.

Første version blev udviklet 8. december 2026 uden versionsstyring og lagt i git 14. december. Derfor starter historikken der. Siden er hver ændring lavet på sin egen branch og samlet i en pull request.

Jeg har brugt Claude (Anthropic) som hjælp til at skrive kode og tests, finde fejl og gennemgå koden. Jeg har truffet valgene, gennemgået og merget hver pull request selv og kan forklare hver linje.

## Licens

MIT
