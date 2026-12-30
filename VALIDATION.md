# Release readiness

EZ Deploy is intentionally small: one custom WordPress theme, one repository, one Lightsail server, one installation per AWS account. Do not describe other configurations as supported until they have been rehearsed independently.

This checklist is for maintainers and testers qualifying the EZ Deploy starter kit, not the normal installation tutorial. If you are setting up your own website, start with the [README](README.md). The following release rehearsals (including deliberately broken deployments and teardown) are deliberately separate from ordinary website operation. The v0.1.0 public beta is not ready for production. For a release rehearsal, use an isolated test site with no real customer data and a separate or explicitly dedicated AWS account. Never run destructive tests against production.

## What has been demonstrated

- The original deployment design is in use on real Term 13 servers.
- The starter has automated setup/server tests and ShellCheck, and has been exercised on a real practice WordPress installation with simulated AWS.
- Those results do **not** prove that a fresh copy can be bootstrapped successfully in a real AWS account, or that it works with the Lightsail WordPress/Bitnami image.

## Rehearsal matrix

Record the date, operating system, architecture, WordPress and PHP versions, repository identity format, and commit SHA for each rehearsal. Keep sanitized evidence (no registration codes, credentials, account IDs, or customer data).

| Environment | Required before claiming support |
| --- | --- |
| Fresh Debian or Ubuntu x86-64 Lightsail instance, conventional WordPress install on HTTPS, new private GitHub repository | Yes: complete all gates below |
| Lightsail WordPress/Bitnami blueprint | Separate rehearsal; mark unsupported/untested until it passes |
| Existing installation/repository, including its OIDC subject format | Verify independently before claiming compatibility |

## Release gates

### 1. Installation and identity

- [ ] Start from a working disposable WordPress site and an exact copy of its theme. Create the private test repository.
- [ ] Run the plan in the intended account and region. Compare inventory before and after: no resources or permissions changed.
- [ ] Follow the README from scratch, register exactly one managed node and verify identity and online status. Re-run setup and ensure it reuses the intended resources.
- [ ] Confirm all ten permission checks. With real AWS authentication, demonstrate rejection of a wrong repository, wrong branch, unauthorized actor, and rerun by another actor; demonstrate that the deployment role cannot target an unrelated node or arbitrary command document.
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

- [ ] Record actual test costs and delete the dedicated test resources when finished (see below).
- [ ] Review the public repository, git history, workflow logs, docs and sample files for credentials, actual infrastructure identifiers and private data.
- [ ] Verify the license and rights to every included file, and provide a private vulnerability-reporting path.
- [ ] Verify the README from a new reader's perspective; update the tested configuration and limitations based on evidence.
- [ ] Tag the exact tested commit for a stable release. Only then remove the pre-release warning; keep unsupported environments explicitly labeled.

## Teardown of the disposable rehearsal

Before deleting anything, confirm the account, region and exact resource ownership. Do not use this list on a shared or production installation.

1. Stop test deployment workflows and check there is no running SSM command.
2. Preserve sanitized evidence and take any final backups needed. If keeping the server, restore a working theme layout and verify the site independently before removing EZ Deploy.
3. Deregister the dedicated managed node and remove its unused registration activation. Delete the dedicated SSM command document and the test deployment/server roles and their policies.
4. Empty and delete the dedicated deployment package bucket. Leave the GitHub OIDC provider alone if any other project uses it.
5. Remove the test GitHub secrets and test repository if no longer needed. Delete the disposable Lightsail instance and test-only snapshots, disks, static IPs, DNS/monitoring resources created for the rehearsal as appropriate.
6. Confirm no test resource remains billable. An account may contain unrelated resources; never delete those to make a bill reach zero.

No unproven checklist box should be marked as passed. A GIF of a successful deployment is not a substitute for failure and recovery evidence.
