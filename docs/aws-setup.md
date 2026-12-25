# AWS setup

What the account owner does once. No access keys are created, and none should be pasted into chat or committed.

1. **Create the account** at [aws.amazon.com](https://aws.amazon.com/) and choose the **free plan**.
2. **Protect the root user.** Turn on multi-factor authentication (MFA). Do not create root access keys.
3. **Create an admin user** in IAM, with MFA, and sign in as that user from here on. Do not set up AWS Organizations, because that switches the account to the paid plan.
4. **Switch the region** to Europe (London), `eu-west-2`.
5. **Create the stack.** In CloudFormation, choose *Create stack*, then *Upload a template file*, and pick [`infra/bootstrap.yaml`](../infra/bootstrap.yaml). Name it `uk-hydrology`, enter an email address for alerts, and leave the other values alone. Tick the box that allows IAM resources.
6. **Confirm the email** from AWS Notifications. Until then, archive failure alerts are not delivered.
7. **Share two values** from the stack's *Outputs* tab: `BucketName` and `GitHubRoleArn`. Neither is a password.

## What the stack creates

| Item | Purpose |
| --- | --- |
| Private S3 bucket | All project data. It is kept if the stack is deleted. |
| Archive job | Copies MOGREPS-UK rain and snow four times a day, at 03:30, 09:30, 15:30 and 21:30 UTC. The first run also collects the previous 29 days. |
| Archive alarm | Emails if the job fails or does not run for a day. It may fire once at the start, before the first run. |
| Budget alert, $10 a month | Emails when spend reaches $5, or is forecast to pass $10. It does not stop spending. A budget you have already made can stay. |
| GitHub role | Lets workflows on this repository's `main` branch read and write the bucket, and nothing else. |

**Expected cost:** under $1 in the first month, settling at about $2.50 a month, taken from free plan credit. See [ADR 0004](adr/0004-lowest-cost-proof-of-concept.md) for the working and what is unchecked.

## If something goes wrong

- **The GitHub identity provider already exists:** the account has been linked to GitHub before, and the template needs a small change to reuse it.
- **A service is not available on the free plan:** AWS confirms S3 is included, but its public pages did not confirm every other service used here. A failed stack rolls back, though the empty bucket may remain.
- **To stop everything:** delete the stack, then empty and delete the bucket.
