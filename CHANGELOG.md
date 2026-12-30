# Ændringslog

Alle væsentlige ændringer i `langord` står her. Versionsnumrene følger [Semantic Versioning](https://semver.org/lang/da/): MAJOR.MINOR.PATCH.

## [1.1.0] - 2026-12-30

### Funktioner

- Streamlit-app, der kører `langord` i browseren: skriv adressen, vælg bredder og tryk *Test*. Resultatet vises med sprogtjek og en fane for hver bredde med antal fund, tabel og skærmbillede. Appen genbruger de samme moduler som kommandolinjen.
- I appen kan man også vælge almindelige computerskærme (1024, 1280, 1440 og 1920 px).

### Rettet

- En side, der svarer for langsomt, gav en halvt engelsk fejl fra Playwright. Nu står der "Siden svarede ikke inden for 30 sekunder", både i appen og på kommandolinjen.

### Udvikling

- 11 nye tests, heraf 10 af appen med Streamlits `AppTest`, så der nu er 93 i alt.

## [1.0.0] - 2026-12-15

Første udgivelse.

### Funktioner

- Tester en side i flere skærmbredder (standard 320, 375 og 768 px). Teksten i overskrifter, links og knapper skiftes ud med lange danske ord, og kun det, der er blevet værre, rapporteres.
- Finder elementer, der stikker ud over skærmen, tekst der er bredere end sin boks, og tekst der skæres af en boks med `overflow: hidden`.
- Tjekker, om siden har `lang="da"`, og om overskrifter kan dele lange ord (`hyphens: auto` eller `overflow-wrap: break-word`).
- Skærmbilleder med fejlene markeret med rødt.
- Rapport som tekst eller JSON, og exit code 0, 1 eller 2, så værktøjet kan køre i CI.
- Forhåndstjek af adressen med httpx: statuskode, omdirigering, content-type og timeout, med danske fejlbeskeder.
- Indstillinger i `langord.toml` eller som miljøvariabler (`LANGORD_WIDTHS`, `LANGORD_TIMEOUT`, `LANGORD_OUT`), tjekket med Pydantic.

### Rettet efter test på rigtige danske sider

- Sider låst af en pop-up gav helt hvide skærmbilleder. Nu tages kun et skærmbillede af det synlige, og rapporten advarer.
- Kort i rækker, man kan scrolle vandret i, gav falske alarmer.
- Et element og elementet inden i det blev rapporteret to gange for samme problem.
- Elementer i en boks med `overflow: hidden` blev målt mod skærmens kant i stedet for boksens.
- En låst side, der blev for bred, blev beskrevet som "kan scrolles vandret". Nu står der "bredere end skærmen".

### Udvikling

- 82 tests med pytest, heraf 9 med en rigtig browser mod lokale testsider.
- ruff, pyright og pytest kører i GitHub Actions ved hver pull request.

### Historik

Første version blev udviklet 8. december 2026 uden versionsstyring og lagt i git 14. december.
