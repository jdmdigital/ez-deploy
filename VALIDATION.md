# Release readiness

EZ Deploy is intentionally small: one custom WordPress theme, one repository, one Lightsail server, one installation per AWS account. Do not describe other configurations as supported until they have been rehearsed independently.

This checklist is for maintainers and testers qualifying the EZ Deploy starter kit, not the normal installation tutorial. If you are setting up your own website, start with the [README](README.md). The following release rehearsals (including deliberately broken deployments and teardown) are deliberately separate from ordinary website operation. The v0.1.0 public beta is not ready for production. For a release rehearsal, use an isolated test site with no real customer data and a separate or explicitly dedicated AWS account. Never run destructive tests against production.

## What has been demonstrated

- The original deployment design is in use on real Term 13 servers.
- The starter has automated setup/server tests and ShellCheck, and has been exercised on a real practice WordPress installation with simulated AWS.
- On December 30, 2026, a fresh Debian 13 x86-64 Lightsail server in a new AWS member account was bootstrapped with conventional WordPress and trusted HTTPS. The real deployment document installed two releases and recovered from a deliberate runtime failure. See the [sanitized rehearsal report](docs/REHEARSAL.md).
- Both GitHub runs were cancelled before a runner started. The administrator-only CloudShell delivery bypassed GitHub OIDC and workflow orchestration; the actual restricted role, full workflow and live identity denials remain unverified. Independent backup contents were inspected, but a separate restore was not performed. The Bitnami image is still untested.
- The checklist below is a release gate, not a claim that each step passed on December 30. Consult the report for the observed subset.

## Rehearsal matrix

Record the date, operating system, architecture, WordPress and PHP versions, repository identity format, and commit SHA for each rehearsal. Keep sanitized evidence (no registration codes, credentials, account IDs, or customer data).

| Environment | Required before claiming support |
| --- | --- |
| Debian 13 x86-64 Lightsail, conventional Apache/PHP-FPM/MariaDB/WordPress, HTTPS | Server-side rehearsal passed; full GitHub delivery and remaining gates required |
| Ubuntu or other Debian release, conventional WordPress, HTTPS | Rehearse independently before claiming compatibility |
| Lightsail WordPress/Bitnami blueprint | Separate rehearsal; mark unsupported/untested until it passes |
| Existing installation/repository, including its OIDC subject format | Verify independently before claiming compatibility |

## Release gates

### 1. Installation and identity

- [ ] Start from a working disposable WordPress site and an exact copy of its theme. Create the private test repository.
- [ ] Run the plan in the intended account and region. Compare inventory before and after: no resources or permissions changed.
- [ ] Follow the README and first-site guide from scratch, register exactly one managed node, verify signature validation, identity and online status, and verify recovery access before closing setup SSH. Re-run setup and ensure it reuses the intended resources.
- [ ] Confirm all ten simulated permission checks (three expected allows, seven expected denials) and record the result separately from real authentication. Run a fresh authorized Actions deployment on the intended branch and verify the actual OIDC role. With real AWS authentication, demonstrate rejection of a wrong repository, wrong branch, unauthorized actor, and rerun by another actor; demonstrate that the deployment role cannot target an unrelated node or arbitrary command document.
- [ ] Confirm the package bucket is private, the GitHub role has no long-lived AWS key, and deployment requires no new inbound SSH/firewall rule.
- [ ] Confirm snapshots and an independent WordPress database/files backup are available. Restore to a separate test instance, not over the original.

### 2. Conversion and normal deployment

- [ ] Capture the live page, accessible assets, theme version, database and uploads before conversion.
- [ ] Convert, verify the original theme remains recoverable, and compare the site before and after. Confirm that a browser can load the actual linked CSS and JS, not merely receive HTTP 200 for an HTML page.
- [ ] Deploy a new version containing an obvious visible change. Verify the version, homepage, login, configured pages, CSS/JS, and site appearance externally.
- [ ] Re-run the unchanged version; verify no unnecessary maintenance page or unexpected changes.
- [ ] Deploy an assets-only change and confirm cache/version behavior with an ordinary browser and a fresh session.
- [ ] Confirm uploads, database and WordPress settings were not modified by the theme deploy.

### 3. Failure and recovery

- [ ] Introduce a PHP syntax error: Checks must fail before the live theme is touched.
- [ ] Introduce a syntactically valid runtime failure, e.g. the deliberate broken hook in the README: deployment must fail, the previous theme must return, and the maintenance marker must be removed when it belongs to EZ Deploy.
- [ ] Test a missing or broken stylesheet or script and document what the automated health checks detect versus what external checks detect.
- [ ] Reject a corrupt or unsafe archive before switching live code. Keep the previous release intact.
- [ ] Test concurrent deployment requests and a pre-existing WordPress maintenance marker: no overlapping theme switch or premature removal of another process's marker.
- [ ] Interrupt GitHub polling during a command on the disposable server. Check the SSM command's final result and website state before retrying. Do not assume a canceled GitHub run canceled the server command.
- [ ] Verify a known-good earlier commit can be deployed again and that the release retention limit works. Test the documented recovery path if the server itself fails mid-deploy.

### 4. Cleanup and publication

- [ ] Keep a private resource and cost manifest throughout setup, testing and cleanup. Record actual test costs and delete the dedicated test resources when finished (see below).
- [ ] Review the public repository, git history, workflow logs, docs and sample files for credentials, actual infrastructure identifiers and private data.
- [ ] Verify the license and rights to every included file, and provide a private vulnerability-reporting path.
- [ ] Verify the README from a new reader's perspective; update the tested configuration and limitations based on evidence.
- [ ] Tag the exact tested commit for a stable release. Only then remove the pre-release warning; keep unsupported environments explicitly labeled.

## Teardown of the disposable rehearsal

Before deleting anything, confirm the account, region and exact resource ownership. Do not use this list on a shared or production installation.

1. Reconcile the private manifest against the account, all used regions and GitHub. Confirm cleanup scope and stop test workflow dispatches. Verify every run and SSM command is terminal; cancelling GitHub alone does not necessarily stop a command already dispatched.
2. Preserve sanitized evidence and take any final backups needed. If keeping the server, restore a working theme layout and verify the site independently before removing EZ Deploy. For a temporary IP certificate, revoke before releasing the address if appropriate; don't expose its private key.
3. Remove test GitHub Actions secrets. Deregister the dedicated managed node and remove its registration activation, even if already used or expired. Delete only the dedicated custom SSM command document (not an AWS-owned document), and dedicated deployment/server roles and inline policies. Delete the test GitHub OIDC provider only after verifying no other project trusts it. Preserve administrative access until cleanup is verified.
4. Stop package writes, clear test-only objects, object versions, delete markers and incomplete multipart uploads if present, then delete the dedicated private bucket. Don't rely on the lifecycle period to finish cleanup.
5. Delete the disposable Lightsail instance (stopping is not deletion), manual/automatic test snapshots, standalone disks, static IPs, DNS/monitoring resources and any separately provisioned services. Check regional default and custom SSH keys; don't rotate shared keys. Remove temporary private CloudShell copies, backups and connection material after preserving the reports. Remove the private test repo only with authorization, and check artifacts, caches and runner charges.
6. Verify inventory in each used region and global services. Review itemized charges by linked account, region and service once billing data arrives; an empty inventory is not proof of zero historical spend. If a new dedicated member account was created solely for the experiment, close it only with separate approval after cleanup, and follow up on final billing and closure state. Never delete or close unrelated resources or accounts.

No unproven checklist box should be marked as passed. A GIF of a successful deployment is not a substitute for failure and recovery evidence.
