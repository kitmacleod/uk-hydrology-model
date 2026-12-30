# Website

An interactive map of the model's results, with daily flows for each catchment. It is a static site: TypeScript, built with Vite.

```
cd site
npm ci
npm run dev      # work on it
npm test
npm run build    # writes ../_site
```

The methods page is `../docs/methods.md`, turned into HTML by the build. The list of measures is added at its `<!-- site: measures -->` line.

`public/data` is generated and committed, so building the site needs no download. After the HBV results change, from the repository root:

```
uv run python -m ukhydro.camels data/camels_gb_v2
uv run python -m ukhydro.website data/camels_gb_v2 results site/public/data
```

The second command re-runs HBV and stops if it no longer reproduces the stored scores. The map shapes only change with a new CAMELS-GB release: `sh scripts/boundaries.sh ../data/camels_gb_v2`, from `site/`.

`.github/workflows/publish.yml` builds the site on every pull request. A push to `main` publishes it only once GitHub Pages is switched on, which has not been done.
