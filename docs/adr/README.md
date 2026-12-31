# Architecture decision records

One file per decision that would be costly to reverse. Copy the shape of an existing record.

- **Status** is Proposed, Accepted, or Superseded by a later record.
- Accepted records are not rewritten. A changed decision gets a new record that links back.
- "Accepted" means the project owner made or confirmed the choice. Everything else stays Proposed.
- The list below is made from the records: run `uv run python -m ukhydro.docs` after adding or changing one.

<!-- generated: adr-index -->

| No. | Decision | Status |
| --- | --- | --- |
| [0001](0001-use-adrs.md) | Record key decisions as ADRs | Accepted |
| [0002](0002-gauged-catchments-first.md) | Start with gauged catchments | Accepted |
| [0003](0003-host-on-aws-london.md) | Host on AWS, in London | Accepted |
| [0004](0004-lowest-cost-proof-of-concept.md) | Keep the proof of concept as cheap as possible | Requirement accepted |
| [0005](0005-four-model-ensemble.md) | Use a four-model ensemble | Proposed |
| [0006](0006-languages-and-own-conceptual-models.md) | Python, JAX, PyTorch and Julia; write our own conceptual models | Proposed |
| [0007](0007-evaluation-protocol.md) | Daily benchmark first, with fixed test periods | Proposed |
| [0008](0008-hbv-structure-and-calibration.md) | HBV structure and per-catchment calibration | Accepted by Kit |
| [0009](0009-website.md) | A static TypeScript website | Proposed |
| [0010](0010-learn-hbv-parameters-from-attributes.md) | Learn HBV parameters from catchment attributes | Accepted by Kit |
| [0011](0011-bedrock-inputs-and-averaged-networks.md) | Add bedrock aquifers and average several networks | Accepted by Kit |
| [0012](0012-topmodel-type-model.md) | TOPMODEL-type model as the second ensemble member | Accepted by Kit |
| [0013](0013-daily-live-run-on-aws.md) | Daily live run on AWS | Proposed |
| [0014](0014-documentation-and-versions.md) | Documentation in the repository, partly generated, with semantic versions | Proposed |
| [0015](0015-scorecard.md) | Judge models by a scorecard | Proposed |
| [0016](0016-several-models-and-live-flows-on-the-site.md) | Several models and live flows on the website | Proposed |
| [0017](0017-what-the-daily-run-keeps.md) | What the daily run keeps from one day to the next | Accepted by Kit |

<!-- end -->
