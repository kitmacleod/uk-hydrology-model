# 0014. Documentation in the repository, partly generated, with semantic versions

**Status:** Proposed, 30 December 2026

## Context
The project owner asked for documentation that stays in step with the code, a changelog and semantic versioning. Scores and settings had been typed by hand into result notes and the website, and one had already fallen behind: the website gave 0.75 as the median NSE for ungauged rivers, from an easier test than the one 0010 says to quote. Several people or agents change the code at once.

## Decision
- **Everything is Markdown in this repository**, so text and code change in one pull request. `docs/methods.md` describes the current state. Result notes and decision records are dated. The original plan stays as a snapshot.
- **Numbers are generated.** `ukhydro.docs` fills marked blocks with periods, parameter ranges, settings, headline scores and the list of decision records. The tests fail if a block is stale.
- **The website shows `docs/methods.md`**, so there is one copy. This follows in a separate change.
- **Changelog by notes.** Each pull request adds a small file in `changes/`, and [towncrier](https://towncrier.readthedocs.io) joins them at release. Editing one shared file would make parallel pull requests conflict.
- **Semantic versions, by effect on flows.** Any change to simulated flows raises the second number. The first numbered version is 0.1.0; 1.0.0 waits for a live version that has run reliably. The rules are in [contributing.md](../contributing.md).

## Alternatives not used
- A shared document or wiki outside the repository: nothing would tie it to the code.
- Quarto or notebooks that run the models when building the docs: that needs the 0.8 GB dataset and long runs on every build. Reading the stored results takes seconds.
- Versions worked out from commit messages: the messages here do not say whether flows change.

## Consequences
- The check covers generated blocks only. Sentences around them can still go stale, so a changed table is the prompt to read them.
- Tables split by baseflow index or region in the result notes are still typed by hand, because they need catchment data that is not in the repository.
