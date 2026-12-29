# 0009. A static TypeScript website

**Status:** Proposed, 29 December 2026

## Context
The results need a site where a map, scores and daily flows work together, on a phone as well as a desktop. Live flows and more models will follow. Running costs must stay close to nothing (0004).

| | TypeScript | Quarto |
| --- | --- | --- |
| Map, charts and search that respond to each other | Direct | Needs custom JavaScript or Observable cells inside the pages |
| Daily flows for 620 catchments | Loaded one group at a time | Embedded in pages, or custom loading code |
| Phone layout | Full control | Good for documents, limited for map tools |
| Long written pages, equations, citations | Plain HTML | Better |

## Decision
- A static site in `site/`: TypeScript and Vite, no framework, MapLibre for the map and uPlot for the charts.
- No server, map tile service or outside request. The data files sit beside the pages.
- `ukhydro.website` makes the data. It re-runs HBV from the stored parameters and stops if the scores differ from those in `results/`.
- Generated data (22 MB, about 12 MB compressed) is committed, so a build needs no 0.8 GB download.
- Only the test period is shown. The locked period (0007) is left out.

## Consequences
- Any static host will do. Where to host it, and whether to make it public, are not decided here.
- Each new version of the data adds up to about 12 MB to the repository's history. **Revisit when** a second model or live flows are added: move the data to object storage then.
- Long written reports would still suit Quarto, beside this site.
