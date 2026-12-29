# EZ Deploy for one WordPress theme — starter kit (review draft)

An intentionally small, sanitized reference implementation inspired by Term 13's actual EZ Deploy pipeline. It is **not a clone of Term 13's infrastructure**, a managed hosting product, or a one-command AWS bootstrap. No account IDs, real host names, keys, credentials, customer data, or deployment targets are included. No public repository has been created; licensing and publication are still decisions for Term 13.

**Status:** draft for a disposable test environment. The reference kit has not been run against AWS or a live WordPress server. The sample theme is a test fixture, not a suitable replacement for an existing site's theme. Read this guide with your AI before making changes.

## What it does

Manual GitHub Actions run on protected `main` → permission and syntax checks → package one theme and append the commit to its version → upload to private S3 → assume a short-lived AWS role via GitHub OIDC → a narrowly authorized SSM document fetches the package and runs an admin-installed Linux deployer → origin health checks and automatic code rollback on ordinary candidate failure. The server handles the switch independently of GitHub's polling. A normal failure is not a guarantee of recovery from power loss, a killed process, a broken rollback, or a database write. Inspect the site and private SSM invocation before retrying any uncertain outcome.

The starter always uses a brief maintenance window for the switch and checks. Term 13's implementation selectively uses maintenance mode for PHP, HTML or JSON changes and supports several applications; this starter deliberately does not. It does not deploy WordPress core, plugins, uploads, database migrations, secrets, or server configuration.

## Files

| File | Purpose |
| --- | --- |
| .github/workflows/ez-deploy.yml | Manual checks, package upload and invoke fixed command |
| scripts/package.py | Theme-only packaging with prohibited-entry checks, version stamp |
| server/deploy.py | Admin-installed unpack, switch, check, rollback, retain releases |
| server/theme.example.json | Placeholder server paths, reload command and health URLs |
| aws/command-document.example.json | Fixed SSM Command document (replace only reviewed placeholders) |
| aws/github-trust.example.json | Exact repository, owner, actor, main and subject OIDC trust |
| aws/github-permissions.example.json | Upload one prefix, invoke one fixed command against one node, poll result |
| aws/node-package-read.example.json | Add read-only permission for this package prefix to separate node role |
| theme/ | Minimal disposable example theme; replace with your own reviewed theme |
| tests/test_deploy.py | Local pack/unpack, malicious archive, version, mocked rollback tests |

## 1. Design before provisioning

Ask the business owner what they do, what the website must do, what data it stores, how painful downtime or lost data would be, and who will maintain it. Recommend the simplest adequate option, including managed WordPress or a static site instead if appropriate. Present list-price itemized monthly estimates, one-time costs, assumptions and potential overages. Wait for approval. Use an isolated account or non-production site for the rehearsal. Confirm account, region and target before *every* write. Keep deployment secrets out of chat, repositories, screenshots and logs.

One Linux/Unix Lightsail with public IPv4 (2 GB RAM, 60 GB disk, $12/month at the Dec 2026 list price) is an example, not a universal choice. Add backup storage, domain, optional logging/alerts, S3, GitHub minutes and SSM usage. Set spending alerts, which are not hard caps. Do not create a load balancer, redundant cluster, paid CDN, separate database, cross-region infrastructure or NAT gateway merely because it is possible.

## 2. Prepare WordPress and its recovery

Use an official current WordPress/Lightsail image appropriate to the account or an approved Linux installation. Exact layout and service commands vary (Bitnami and distribution packages differ); this kit assumes Python 3.11+, PHP CLI matching the web runtime, curl, TLS at the origin, and a reload command the administrator has confirmed. Verify the actual WordPress document root, active theme slug, web user and PHP caching behavior. Configure static public address, DNS, valid HTTPS and renewals; test both logged-out home and login, from outside. Limit inbound firewall access to web ports and a verified restricted emergency administration path; do not open SSH to the internet for GitHub. Ensure admin and GitHub MFA and recovery. Keep OS, PHP, WordPress and plugins patched.

Create an automatic daily Lightsail snapshot and a separate scheduled, encrypted off-server copy of consistent WordPress database and files (uploads, themes, plugins, configuration as appropriate). Test restoring to a different isolated instance, including WordPress login, media, posts and a known record. Review access permissions, disk use, backup expiry and alerts. Backups cannot exist only on the instance being backed up. Confirm exact RPO/RTO and who restores. No migration should be included in the starter release. Never restore old customer orders just because CSS broke.

## 3. Set up the server's management identity

Use AWS Systems Manager hybrid activation for the Lightsail Linux node. In the right account/region and after a recovery snapshot, create a separate SSM service role for this managed node. Start from current AWS hybrid-managed-node setup guidance; review minimum managed-node messaging, registration and reporting actions in the target region, with scoped trust for SSM and your account. Attach the rendered node-package-read policy from this kit so it can read only this theme prefix. Do not grant the node access to unrelated buckets or secret stores. Do not grant GitHub the node role.

Make a one-use, short-expiry activation, install the current AWS-signed SSM Agent using AWS's OS/architecture-specific instructions and register it securely in the target region. The activation expires and is sensitive; do not paste it into chat or a public repo. Remove local temporary installers/activation material safely. Keep the agent updated (secure ENV_VAR interpolation requires agent 3.3.2746.0 or newer). Verify its managed-instance ID, Online status, outbound HTTPS connectivity to SSM and S3, and a benign admin-run check. Do not clone a managed-node identity when restoring from snapshots; re-register the restored node. Keep interactive emergency access separate.

Create a private S3 bucket with Block Public Access, encryption at rest, HTTPS-only policy, and a short lifecycle for release packages (e.g. 30 days). No public object access or public ACLs. If using a customer-managed KMS key, additional carefully scoped AWS permissions and charges may apply; SSE-S3 is sufficient for this starter's code packages. Use the bucket's region and exact object prefix consistently.

## 4. Bootstrap the theme release layout (one-time, admin only)

On the isolated server, choose a managed root such as /srv/ez-deploy/wordpress-theme, outside the web root, and a private root-owned incoming directory /var/lib/ez-deploy/incoming. Install the provided deploy.py as /usr/local/lib/ez-deploy/deploy.py with root owner, no web-user write access. Copy and edit theme.example.json as /etc/ez-deploy/theme.json, root owned/permitted only to administrators. Replace every placeholder. Require root ownership and non-writable-by-web-user permissions for the release directories, parent of theme symlink, deployer, document and configuration; ensure Apache/PHP can read and follow the links. Do not let the web user write to deployed code. Review the selected theme for deliberately writable directories; this starter does not support themes that need write access.

A managed layout looks like this (the first release directory uses 40 lowercase hex characters, a hyphen, then 32 lowercase hex characters; use a known commit or a documented bootstrap identifier and a random suffix):

```text
/srv/ez-deploy/wordpress-theme/
  <commit>-<random>/
    style.css
    functions.php
    ...
  current -> <commit>-<random>/
<actual-wp-root>/wp-content/themes/<your-slug> -> /srv/ez-deploy/wordpress-theme/current
```

Before switching, copy the **known-good, existing active theme** to a first immutable release; verify its contents and preserve the original theme directory privately outside the web root. Test ownership, path resolution, and same-host atomic pointer replacement on a disposable copy. The one-time conversion of a real active theme directory to the symlink needs an explicit approved maintenance window and a rollback plan. Do not run a generic rm/mv command against your live theme. On Bitnami, locate and validate the real web/PHP reload commands instead of assuming systemctl reload apache2. For the example, install and activate the sample theme only on a disposable WordPress site using slug ez-example.

The theme must enqueue at least one asset with the exact Version header as its ver query value. Sample functions.php illustrates that. Set asset_path to that URL path (including slug), configure origin TLS hostname and two to five read-only health pages with normal status 200 and complete HTML. Test with curl against loopback and correct TLS/SNI. No disabling TLS verification. Account for redirects, page caching, OPcache, plugins, and CDNs. Configure caches to bypass origin probes; test the maintenance page from outside and ensure the random bypass header is never cached, exposed or logged. Verify the existing version passes before moving forward. Use a separate read-only external check after deployment; localhost probes cannot see DNS/CDN failures.

## 5. Install narrow AWS permissions and fixed command

Have an administrator render the JSON examples; never commit rendered IDs or configuration. Review all placeholders, IAM trust and effective restrictions before enabling. The command document must be named EZDeploy-WordPressTheme; publish and pin a reviewed positive numeric document version. SSM Agent runs commands with elevated privileges, so a workflow must not be able to submit arbitrary shell commands, mutate the document, modify the server deployer, pass roles, or open firewalls. This document downloads only an object of the prescribed commit/checksum shape and invokes a fixed admin-installed script. Use current SSM ENV_VAR interpolation and test that the download plugin writes the expected exact local file path. Protect the incoming directory. Remove downloaded packages/abandoned stages using a narrowly scoped admin cleanup procedure; failed candidates may remain for review and consume storage.

Set up the GitHub OIDC identity provider in IAM with audience sts.amazonaws.com. Use the rendered github-trust example for the exact protected main ref, repo and owner IDs, authorized actor ID, and appropriate exact subject. GitHub's newer immutable subject includes owner/repo IDs; older repos may use the previous name-only subject, so verify the actual format and use exactly one observed, reviewed subject. Do not log the token or widen to a wildcard to fix errors. This template uses branch-style subject (no GitHub environment on authenticated jobs). If adding a protected GitHub production environment, change the subject to that environment and preserve exact ref, repo and actor conditions. If your verified token carries a supported job_workflow_ref claim, further constrain it to the exact approved workflow path/ref; AWS documents that claim for reusable workflows. An approved reusable workflow is another way to bind the deployment to fixed code. Main must be protected, workflow edits reviewed, and authorized actor account protected by MFA; trust in repo/actor/ref alone does not bind to one YAML file. The production Term 13 implementation has additional workflow identity restrictions.

Attach the rendered github-permissions policy to the GitHub deploy role. The status lookup example uses Resource: * because this action cannot be scoped as the SendCommand resources can; assess its account-wide metadata visibility, keep diagnostics private and do not grant broad extra SSM access. Review policy simulation including a known forbidden action and explicit region. Test real expected denials in disposable infrastructure: another repo, unauthorized actor, PR or other branch, wrong node, arbitrary AWS-RunShellScript document, modifying the fixed command, opening firewall, and unrelated S3 prefix. No attempt should touch production. Confirm that allowed action succeeds and that the expected denied actions are actually denied. If GitHub's standard permissions or OIDC claim mappings change, stop and re-check official docs rather than broaden the role.

## 6. Configure GitHub

Start private. Commit the starter and replace theme/ with your approved one-theme source (no WordPress install, config, uploads or database exports). The Actions workflow only runs manually and refuses anything except protected main and the configured user. In Settings > Secrets and variables > Actions:

- Secrets: EZ_DEPLOY_ROLE (role ARN), EZ_DEPLOY_BUCKET (bucket name), EZ_DEPLOY_NODE (SSM mi- managed node ID). These identifiers are not credentials, but don't publish them needlessly.
- Variables: DEPLOY_ACTOR_ID (numeric GitHub user ID), EZ_DEPLOY_REGION, EZ_DEPLOY_DOCUMENT_VERSION (positive numeric version).
- Configure review/protection for main; never allow unreviewed PR code to execute with cloud identity. Confirm required branch protections are available on your GitHub plan.
- Review pinned third-party action commits and their current support, runner PHP version, and explicit runtime checks for your actual theme. The AWS credentials are short-lived OIDC sessions; no long-lived keys in Actions.
- Add real tests for your theme, JSON/JS syntax where relevant, and server compatibility. A syntax check is not QA. Do not include code that modifies tables or other persistent data automatically.

## 7. Prove success and failure before production

```sh
python3 -m unittest discover -s tests -v
```

Run these local tests with Python 3.11+. Inspect generated archive for theme files only. On disposable infrastructure, first deploy a version-only change. In Actions select EZ Deploy (starter), branch main, Run workflow. Verify the result privately in AWS, external HTTPS/home/login, new asset version, pages, browser desktop/mobile, and no new inbound SSH or persistent AWS keys. Next commit a controlled *runtime* failure in the disposable theme; confirm preflight passes, rollback happens, previous version returns, maintenance clears and the workflow reports failure. Also test a syntax failure which must never touch the site, archive rejection, stale cache, failed rollback, expired package, denied calls and GitHub polling disruption. Restore the known-good commit. Record timings and versions; do not claim rollback on failure until proven.

## 8. If something goes wrong

An unsuccessful or timed-out GitHub run is an unknown state until verified. Check the full SSM invocation privately, external site, origin and active pointer. If pending.json exists, the server refuses another deploy: pause and inspect the recorded previous and candidate targets. Under explicit approval use the fixed admin procedure to switch current back to the known-good retained release on the same filesystem, reload the actual service, test externally, then remove the starter's own stale maintenance file and journal only when confirmed safe. Do not delete WordPress's maintenance file if another update owns it. If the server is lost, restore to an isolated instance from tested backups and re-register SSM. Do not roll back database changes automatically. A restored code folder is not a restored site.

Keep at least 10 successful recent releases (starter protects current and prior, and may retain more); prune failed candidates, incoming files and snapshots according to approved retention and verify disk usage. Review package bucket usage, logs, backup restoration, patching, certificates, access controls and billing regularly. Remove unused test infrastructure after approval. The kit deliberately does not automate AWS account creation, DNS cutover, backup restoration, admin installation or production migration.

## References

- https://aws.amazon.com/lightsail/pricing/
- https://aws.amazon.com/systems-manager/pricing/
- https://docs.aws.amazon.com/systems-manager/latest/userguide/systems-manager-managedinstances.html
- https://docs.aws.amazon.com/systems-manager/latest/userguide/run-command.html
- https://docs.aws.amazon.com/systems-manager/latest/userguide/documents-creating-content.html
- https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_iam-condition-keys.html
- https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws
- https://docs.github.com/en/actions/reference/security/oidc
