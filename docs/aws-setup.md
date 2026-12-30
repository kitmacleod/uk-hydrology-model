# AWS setup

What the account owner does once. No access keys are created, and none should be pasted into chat or committed.

AWS has had two kinds of account since late 2026. Steps 1 to 3 depend on which one you have.

| | New sign-up ("projects") | Advanced sign-up (the older kind) |
| --- | --- | --- |
| How to tell | *Manage projects* appears in the console | Your account menu has *Security credentials* |
| 1. Sign in | With your AWS Builder ID, then choose your project | As the root user, once only |
| 2. Turn on multi-factor authentication (MFA) | In [AWS Settings](https://settings.aws.com/), reached from *Manage projects* | In *Security credentials*. Do not create root access keys. |
| 3. Admin user | Not needed. There is no root user, and IAM users cannot sign in to the console. | Create one in IAM, with MFA, and use it from here on. Do not set up AWS Organizations, because that ends the free plan. |

On the new sign-up, AWS creates an organization for you. That is normal.

4. **Check the region** at the top right of the console. It must say Europe (London), `eu-west-2`. On the new sign-up it is set from your contact address and cannot be freely changed. If it is not London, stop and say so before going on.
5. **Create the stack.** In CloudFormation, choose *Create stack*, then *Upload a template file*, and pick [`infra/bootstrap.yaml`](../infra/bootstrap.yaml). Name it `uk-hydrology`, enter an email address for alerts, and leave the other values alone. Tick the box that allows IAM resources.
6. **Confirm the email** from AWS Notifications. Until then, archive failure alerts are not delivered.
7. **Share two values** from the stack's *Outputs* tab: `BucketName` and `GitHubRoleArn`. Neither is a password.

## Updating the stack

Needed when `infra/bootstrap.yaml` changes. It does not touch the data in the bucket. The buttons are from [AWS's guide](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/using-cfn-updating-stacks-direct.html), read on 30 December 2026.

1. Download [`infra/bootstrap.yaml`](../infra/bootstrap.yaml).
2. In the AWS console, check that the region is Europe (London). Type `CloudFormation` in the search bar and open it.
3. On *Stacks*, choose `uk-hydrology`, then *Update*.
4. Choose *Replace existing template*, then *Upload a template file*, *Choose file*, and pick the downloaded file. Choose *Next*.
5. Leave every value as it is. Choose *Next*.
6. Tick *I acknowledge that this template may create IAM resources*. Choose *Next*.
7. Under *Change set preview*, check that `DataBucket` is **not** listed as replaced or removed. Choose *Update stack*.
8. Wait for `UPDATE_COMPLETE`, usually a few minutes.

The daily run then holds stand-in code until the *deploy live run* workflow has run on `main`, so an alarm email before that is expected.

## What the stack creates

| Item | Purpose |
| --- | --- |
| Private S3 bucket | All project data. It is kept if the stack is deleted. |
| Archive job | Copies MOGREPS-UK rain and snow four times a day, at 03:30, 09:30, 15:30 and 21:30 UTC. The first run also collects the previous 29 days. |
| Archive alarm | Emails if the job fails or does not run for a day. It may fire once at the start, before the first run. |
| Daily model run | Runs HBV on live weather at 10:30 UTC and saves the flows under `live/` in the bucket ([ADR 0013](adr/0013-daily-live-run-on-aws.md)). |
| Daily run alarm | Emails if the run fails, falls behind or does not happen for a day. |
| Budget alert, $10 a month | Emails when spend reaches $5, or is forecast to pass $10. It does not stop spending. A budget you have already made can stay. |
| GitHub role | Lets workflows on this repository's `main` branch read and write the bucket, and update and start the daily run. Nothing else. |

**Expected cost:** under $1 in the first month, settling at about $2.50 a month, taken from free plan credit. See [ADR 0004](adr/0004-lowest-cost-proof-of-concept.md) for the working and what is unchecked.

## If something goes wrong

- **The GitHub identity provider already exists:** the account has been linked to GitHub before, and the template needs a small change to reuse it.
- **The stack fails:** note the first red line in the stack's *Events* tab. AWS [lists every service used here](https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html) as available on the free tier of the new sign-up, but the template has not been run in a real account. A failed stack rolls back, though the empty bucket may remain.
- **GitHub cannot assume the role:** see the note below.
- **To stop everything:** delete the stack, then empty and delete the bucket.

## Will AWS's managed policies block GitHub?

Probably not, but this is untested. On the new sign-up, AWS applies a [fixed policy](https://docs.aws.amazon.com/accounts/latest/reference/scps-and-rcps-for-projects.html) that denies S3 and STS requests from outside your organization.

- **Signing in from GitHub:** the denial only applies when the request carries `aws:PrincipalArn`. AWS [adds that key to signed requests only](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_condition-keys.html). GitHub's sign-in call, `AssumeRoleWithWebIdentity`, is unsigned, so the denial should not match.
- **Using the bucket afterwards:** GitHub then acts as a role inside your organization, which the policy allows.
- **The archive job:** it does not use GitHub at all. The policy protects your resources, not the Met Office bucket, so reading that is unaffected.

The first workflow should therefore be a small one that signs in and lists the bucket. If it is refused, the archive keeps running, and only access from GitHub needs another route.
