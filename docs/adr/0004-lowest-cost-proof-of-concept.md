# 0004. Keep the proof of concept as cheap as possible

**Status:** Requirement accepted, 25 December 2026. The design below is proposed.

## Context
The project owner wants the lowest possible bill for the proof of concept. An always-on 8 vCPU machine costs [about $340 a month](https://www.doit.com/compute/spot/eu-west-2/m7i.2xlarge), which rules it out.

The account will use the [AWS free plan](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html): $100 of credit, up to $100 more for set-up activities, and no charges while on the plan. It ends after six months or when the credit runs out. The account then closes, and its data is deleted 90 days later unless it is upgraded.

MOGREPS-UK is the only live input that needs archiving now, because its public copy lasts 30 days. Radar and UKV have two-year public archives.

## Decision
- **Archive less.** Copy rain and snow from four MOGREPS-UK runs a day (00, 06, 12 and 18 UTC), not all 24. Delete raw grids after 90 days.
- **Keep extracts.** Before those 90 days are up, add a job that reduces each run to catchment averages, and keep those. All 671 catchments come to roughly 2 MB a run before compression.
- **Run only when needed.** Use Lambda for the archive and extracts. Consider Fargate only if a model run will not fit Lambda's 15-minute limit.
- **Train off AWS.** The HBV-type model should not need a GPU. The LSTM does, so use the owner's own machine or a free GPU notebook.
- **No** always-on machines, managed databases, NAT gateways or load balancers.

## Expected cost of the archive
| | Amount | Monthly cost |
| --- | --- | --- |
| Day one, including 29 days of back-fill | about 31 GB | under $1 |
| Level it settles at, after about two months | about 97 GB | about $2.50 |
| All 24 runs, kept forever, for comparison | about 2.3 TB after a year | about $55 and rising |

These use about $0.024 per GB-month for storage. That is an approximate London rate and has not been checked on the AWS price list. The Lambda, scheduling, alarm and email use should fall within always-free allowances. Costs are drawn from credit while on the free plan.

## Consequences
- Lagged ensembles get 3 members per archived run, so testing six-run, 18-member lagging must use runs up to 30 hours old. The live system can still read all 24 runs directly from the public bucket.
- Grids older than 90 days are lost. The full grid phase would have to raise `KeepRawDays` in advance.
- One LSTM training run took an estimated 73 hours on a 4-core CPU, so skipping the GPU is not practical.
- **Before the free plan ends,** either upgrade the account or copy the bucket elsewhere. At under 100 GB, the copy should fit in the monthly free transfer allowance.
- On an advanced sign-up account, do not join AWS Organizations or set up Control Tower, because either one switches it to the paid plan. The new project-based sign-up creates an organization by itself, which is expected.
- The new sign-up's free tier does not allow Spot machines or the Glacier Flexible and Deep Archive storage classes. This design uses neither.
