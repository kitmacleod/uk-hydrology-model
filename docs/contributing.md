# Changing the code, docs and version

## Where things are written down

| What | Where | Kept current? |
| --- | --- | --- |
| How the models work now, and how well | [methods.md](methods.md) | Yes |
| Results of one experiment | [results/](results) | Dated. The main tables follow `results/*.csv` |
| What was tried and learned, including what failed | [tried.qmd](tried.qmd) and the pages beside it | Yes. Scores and figures are calculated when the site is built |
| Why something was chosen | [adr/](adr/README.md) | Dated. A changed decision gets a new record |
| What changed, and when | [CHANGELOG.md](../CHANGELOG.md) | Yes |

## In every pull request

1. **Update the text** that describes what you changed, in the same pull request.
2. **Refresh the generated parts:** `uv run python -m ukhydro.docs`. If a table changes, read the sentences around it: the check cannot tell whether they still hold.
3. **Add a change note** if you changed `src/`, `infra/`, `site/src/` or `results/`: a file `changes/+short-name.TYPE.md` with one sentence a reader of the changelog would understand. Do not edit `CHANGELOG.md` itself.

| `TYPE` | Use it when |
| --- | --- |
| `results` | Simulated flows or scores change |
| `added` | There is something new |
| `changed` | Something works differently, but flows stay the same |
| `fixed` | A fault is corrected, but flows stay the same |

4. **Log what you tried** in `docs/tried.qmd`, including what you dropped, with its number. Mark it † if the output was not kept. If it changes the story, update the page it belongs to.

The `test` workflow fails if a generated part is stale or a note is missing.

To generate another table, add a function to `BLOCKS` in `src/ukhydro/docs.py` and put `<!-- generated: name -->` and `<!-- end -->` where it belongs. `parameters(model)` works for any model with a `PARAMS` table laid out like the one in `hbv.py`.

## Version numbers

The version lives in `pyproject.toml`, and code reads it as `ukhydro.__version__`. Before 1.0.0:

- **Second number (0.1.0 to 0.2.0):** a new model, data source or feature, any change to simulated flows or scores, or a change to the layout of stored files.
- **Third number (0.1.0 to 0.1.1):** everything else, where flows stay the same.

1.0.0 is for a live version that has run reliably, and is the project owner's decision. After it, the first number changes when flows or files are no longer comparable with earlier ones.

Stored runs record the version and the git commit, because `main` moves between versions.

## Making a release

In a pull request of its own:

```
uv version 0.2.0
uv run towncrier build --yes
uv run python -m ukhydro.docs
```

Merging it tags the commit and publishes a GitHub release with that part of the changelog.
