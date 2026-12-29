# 0001. Record key decisions as ADRs

**Status:** Accepted, 24 December 2026

## Context
The project combines several models, languages, data sources and hosting choices. The reasons behind them are easily lost.

## Decision
Keep a short record in `docs/adr` for each decision that would be costly to reverse. Write it in the same change as the work it affects.

## Consequences
Small, easily reversed choices stay in code and pull requests. Records are kept when superseded, so the history stays readable.
