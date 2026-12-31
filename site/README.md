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

`public/data` is generated and committed, so building the site needs no download. After the results of either model change, from the repository root:

```
uv run python -m ukhydro.camels data/camels_gb_v2
uv run python -m ukhydro.website data/camels_gb_v2 results site/public/data
```

The second command re-runs both models and stops if they no longer reproduce the stored scores. TOPMODEL needs `Derived/topographic_index.csv`, made by `ukhydro.terrain`, in the data folder. The map shapes only change with a new CAMELS-GB release: `sh scripts/boundaries.sh ../data/camels_gb_v2`, from `site/`.

`.github/workflows/publish.yml` builds the site on every pull request. A push to `main`, and scheduled runs at 10:47, 12:37 and 15:17 UTC, publish it to <https://kitmacleod.github.io/uk-hydrology-model/>.

**Live flows** are not in the repository. On `main`, `publish.yml` copies `live/latest.json` from the private AWS bucket to `data/live.json` in the built site. Pull requests and local builds have none, and the site says so. To work on that part, put a file with the same layout at `public/data/live.json`, which git ignores.

GitHub can start scheduled runs late or drop them: its run due at 11:20 UTC on 31 December 2026 had not started by 14:45. That is why there are three. If the flows are old, choose "Run workflow" on the workflow's page. GitHub also stops scheduled workflows in a public repository after 60 days without a commit. It emails first, and the Actions tab has a button to switch them on again.
