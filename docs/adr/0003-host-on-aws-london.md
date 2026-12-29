# 0003. Host on AWS, in London

**Status:** Accepted, 24 December 2026

## Context
The Met Office publishes UKV, MOGREPS-UK and radar in public S3 buckets in `eu-west-2` (London). One MOGREPS-UK run is about 263 GB. Even the subset needed here is large:

| Input | Volume read |
| --- | --- |
| MOGREPS-UK rain and snow, 24 runs a day | about 190 GB a month |
| MOGREPS-UK fields for evaporation, 4 runs a day | about 400 GB a month |
| Radar | about 1.5 GB a month |

These are based on file sizes measured on 24 December 2026.

Options considered:

| | AWS London | Cloudflare | AWS compute, Cloudflare R2 for serving |
| --- | --- | --- | --- |
| Reading Met Office data | Same region, free transfer | Over the internet | Same region, free transfer |
| Compute | Any size, GPUs available | [Up to 8 vCPU, 24 GiB and 40 GB disk](https://developers.cloudflare.com/containers/platform/limits/) by default; no GPU type listed | Any size, GPUs available |
| Storage per GB-month | [about $0.023](https://upstash.com/blog/aws-s3-pricing-explained-2026) | [$0.0185 from January 2027](https://developers.cloudflare.com/r2/pricing/) | Mix of both |
| Data sent to users | [about $0.09 per GB after 100 GB a month](https://upstash.com/blog/aws-s3-pricing-explained-2026) | Free from R2 | Free from R2 |
| Parts to run | One provider | One provider | Two providers |

The AWS prices are US East figures from a third-party guide. Check London prices before relying on them.

Egress is charged on what leaves AWS. It does not apply to reading the Met Office buckets from the same region. Reading them from Cloudflare would not add an egress bill for us either, because the buckets allow anonymous reads. The cost there would be slower transfers and tighter compute limits.

## Decision
Use AWS in `eu-west-2` for storage and computing. Do not add Cloudflare yet.

## Consequences
- The account starts on the [AWS free plan](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html). See [0004](0004-lowest-cost-proof-of-concept.md) for what that means.
- Raw grids, model states and archives stay inside AWS. Only small products leave: forecasts at gauges, map tiles and scores.
- Everything runs in standard containers and uses the S3 API, so moving parts elsewhere stays possible.
- **Revisit when** egress passes 100 GB a month or a public map is planned. The likely change is to publish through R2 and keep computing in AWS.
