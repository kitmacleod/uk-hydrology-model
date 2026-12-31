# 0017. What the daily run keeps from one day to the next

**Status:** Accepted by Kit, 31 December 2026: leave the runs and the archive as they are while the free plan covers them

## Context
The daily job re-runs HBV from 1 October 2026 every day (0013). Kit asked for a more efficient cache, depending on cost, because that looks like a lot of repetition.

**The slow part is already cached.** The weather is downloaded once. Each day's catchment averages are kept in `live/weather.npz`, so a normal run reads one new day of weather, not three months. Only the model equations are repeated.

| Part of a run | Time |
| --- | --- |
| Reading and averaging one new day of weather, 32 files | 3.5 s |
| HBV for 620 catchments over 90 days, from 1 October | 0.01 s |
| The same over a year | 0.04 s |
| The same over three years | 0.11 s |
| Writing the results | 0.1 s |
| A whole run on AWS with no new weather to read, start to finish | 15 to 20 s |

The last row is from four deployments on 30 and 31 December. The others were timed on one processor core outside AWS. Nearly all of the 15 to 20 seconds is outside the model; most is probably waiting for the river gauge services, which was not timed separately.

**What it costs**, at the [AWS price list](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSLambda/current/eu-west-2/index.csv) for London in December 2026:

| | Use in a month | Monthly cost |
| --- | --- | --- |
| Daily run, if it takes 30 s | about 1,600 GB-seconds | $0.03, or nothing within the free 400,000 |
| Of which, repeating HBV for a year of days | about 2 GB-seconds | under $0.0001 |
| Archive of the MOGREPS-UK ensemble, once it settles at about 97 GB | storage and 30,000 copies | about $2.50 |

These are estimates. The bill has not been seen.

**Free cover.** Lambda's allowance does not run out. The archive's storage has no such allowance, so it draws on the [free plan's credit](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html): about $15 of at least $100 over six months. The account was set up around 25 December 2026, so the plan ends around 25 June 2027. The account then closes unless it is upgraded, and its data is deleted 90 days later.

## Decision
**Keep re-running HBV from the start for now.** Saving its stores would save under a hundredth of a cent a month and add something that can go wrong.

**When a model makes repetition expensive, use monthly checkpoints**, designed as follows but not built:

1. **On the first of each month, save** the five stores and the last six days of runoff before routing. Routing spreads runoff over seven days, so the stores alone are not enough.
2. **Each run starts from the latest checkpoint before the 90 published days.** It then never covers more than about four months, however long the live run lasts.
3. **Each checkpoint carries a fingerprint** of the parameters, the model code, the starting stores and all the weather before it. If any of these changes, the checkpoint is ignored and rebuilt from the weather record.

The weather record stays the only thing that matters. Checkpoints can be deleted at any time, so a bad day cannot carry forward unnoticed, which was the reason 0013 gave against saving stores.

**Build it when the model itself takes more than about a minute a run.** HBV at 620 catchments would need over a thousand years of days to reach that. An hourly model on a 1 km grid of Great Britain might take six minutes to repeat a year, by scaling up the timings above, and about two with checkpoints.

## Alternatives not used
- **Saving stores every day and continuing from them:** the least computing, but a bad or revised day stays in the stores.
- **Keeping past simulated flows too:** each run could then cover a few days only. It is a second record to keep consistent, and is worth adding only if four months is still too slow.
- **A smaller or cheaper processor:** the whole job costs nothing within the free allowance.

## Consequences
- The daily run stays as it is: no code changes.
- Running `ukhydro.live_setup` every few months already moves the start date forward, which limits the repetition.
- **The ensemble archive is almost the whole bill**, and no model uses it yet. Keeping 30 days of it, not 90, would settle at roughly $1 a month, but older ensemble forecasts would be lost for good.

## Checks
HBV was run over 90 live days in one go, then restarted at day 60 from saved stores and six days of runoff. The flows for the last 30 days were identical.
