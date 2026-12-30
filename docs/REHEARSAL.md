# What the other robot found

**Real AWS rehearsal — December 30, 2026 — public beta v0.1.0.** Tested [source snapshot `9470044`](https://github.com/jdmdigital/ez-deploy/tree/94700443a61326fad46304d0e9ccb698dc3a5a71). We gave a fresh AI the README, a small fictional business and a budget-conscious instruction to test the kit. It recommended managed WordPress for the actual business before proceeding with the explicitly temporary test. No real business or customer data was used.

## Result

| Test | Observed result |
| --- | --- |
| Platform | New AWS member account; one Debian 13 x86-64 Lightsail instance, 1 GB RAM, Apache, PHP 8.4.29 FPM, MariaDB, WordPress 7.2 |
| Public HTTPS | Trusted Let's Encrypt short-lived IPv4 certificate; no domain purchased |
| Setup and conversion | One verified online Systems Manager agent; original theme preserved; pre/post-conversion HTML and CSS identical |
| Policy simulation | Three expected allows and seven expected denials; no live GitHub token or wrong-actor/branch test |
| Backups | Available snapshot, independent database export and files archive with inspected content; separate restore not tested |
| Two good releases | Version-only update then visible design change delivered through the real AWS deployment command; origin pages and external browser verified |
| Deliberately broken release | PHP syntax checks passed but the runtime broke the homepage (HTTP 500) |
| Automatic recovery | Previous release restored; server measured **9.7 seconds of maintenance**, and an external request saw 503. Homepage and stylesheet then matched their saved known-good bytes. Selected content, settings and upload fingerprints remained unchanged. The broken source was corrected separately. |
| Full GitHub Actions delivery | **Not verified.** Both workflow runs waited for a hosted runner and were cancelled; all jobs terminal, no package or command reached AWS from those runs. |

## The surprises

- One organization-controlled AWS region denied read-only Systems Manager inventory calls despite administrative access. An already-permitted region worked with no change to organization policy.
- The private repository import initially had Actions disabled.
- The default AWS agent selection was older and signature verification failed on the Debian image. Adding GnuPG and selecting the current signed agent worked; signature validation was not bypassed.
- An early status query for a command's deployment step returned `InvalidPluginName`; rereading the same command yielded the result rather than dispatching a duplicate.
- The README assumed the starting server and HTTPS site already existed. An empty AWS account is not a preconfigured WordPress host.

## What the fallback proved—and didn't

An administrator in CloudShell obtained the exact three theme files from the private commits, checked Git blob IDs and PHP syntax, applied the version stamp, created and hashed packages, uploaded them to the private bucket, and dispatched the actual fixed Systems Manager document. All installation, health checks, maintenance and rollback were performed by the real server-side code. This was not a mocked AWS run.

It did **not** test GitHub-hosted runner acquisition, OIDC federation, use of the restricted deployment role, GitHub's own package checks, workflow polling or final report. We cannot attribute the queue delays to the earlier GitHub incident. See [GitHub Status](https://www.githubstatus.com/) for service information. The original Term 13 deployment system has real-use experience, but that does not replace end-to-end testing of this starter.

Also untested: Bitnami, separate backup restoration, real traffic or transactions, concurrent operations, interrupted polling, corrupted archives, cache/CDN behavior, and release retention. The [validation checklist](../VALIDATION.md) remains the gate to production readiness. This is a useful beta result, not a stable-release certification.

## What changed in the public docs

The [first-site guide](FIRST-SITE.md) and [troubleshooting guide](TROUBLESHOOTING.md) now distinguish host installation from deploying a theme, explain the first workflow and permitted-region failures, clarify registration and actual permission testing, and describe how to validate recovery and maintain a private resource manifest. The sample site, account identifiers, credentials, resource names, and original private reports are not published. Cleanup and final charges are reconciled separately; this report does not assert teardown completed.
