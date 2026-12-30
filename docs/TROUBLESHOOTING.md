# Troubleshooting

These notes are based on the first real AWS [rehearsal](REHEARSAL.md). Check the actual account, repository, region, and runtime in front of you. Do not change shared policies, add general-purpose credentials, or weaken security just to get a green checkmark.

## The first run is queued or Actions are disabled

An imported private repository may have Actions disabled. Review the copied workflow and ensure its actions and `main` are trusted. Enable GitHub Actions for that repository under **Settings > Actions > General** as permitted by the owner's policy (or accept the enablement prompt on its Actions tab). Dispatch the discovery run before adding deployment secrets.

- When the first Permission job runs without the three AWS settings, it is supposed to stop with a red status and four lines in its job summary. A job that has not acquired a runner hasn't reached that check.
- If a job stays queued, check [GitHub Status](https://www.githubstatus.com/), repository Actions settings, hosted runner availability, policy and billing/usage limits. Don't repeatedly dispatch the same run. Cancel an obsolete discovery run, confirm the run and jobs are terminal, and confirm no package or SSM command reached AWS before continuing or adding secrets.
- If the discovery job cannot run, the four settings can be obtained independently using the verified private repository and the intended signed-in deployer's GitHub metadata. With GitHub CLI authenticated as that account, substitute your private repository, not the public starter:

```sh
gh api repos/OWNER/REPO --jq '{REPO: .full_name, REPO_ID: .id, OWNER_ID: .owner.id}'
gh api user --jq '{login: .login, ACTOR_ID: .id}'
```

Verify the full repository name, numeric repository ID, owner's numeric ID, and intended actor's numeric account ID. Copy just the four values into your local private `settings.env`. The numeric IDs are not account passwords; do not publish your settings. The user endpoint must represent the actual authorized actor that will dispatch, not a bot or another account.

If GitHub eventually runs, start a **fresh** authorized run on `main`. Do not bypass OIDC by adding AWS keys. An administrator can test the server side independently in a dedicated rehearsal, but that does not exercise the workflow's own identity, restricted role, package checks, polling or reporting. Do not treat that fallback as a working one-click deployment. See the [report](REHEARSAL.md).

## AWS says Access Denied

Plan is read-only. It queries a mixture of Lightsail, S3, IAM and Systems Manager inventory. Unknown means a read did not complete, not that a resource is absent. **Do not apply a plan with unknown inventory.** Record the account privately, region, AWS operation, exception type and an error message with IDs/ARNs removed.

An organization-level service control policy (SCP) is a guardrail. It can deny an API call even when the operator has the AdministratorAccess policy. An ordinary IAM allow will not override an explicit SCP deny. See [AWS's SCP documentation](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_scps.html).

In the rehearsal, `ssm:DescribeDocument` and `ssm:DescribeInstanceInformation` failed in one region; an additional `ssm:DescribeActivations` inventory query was denied as well. A different region already allowed by the organization passed the unchanged plan. No organization policies were modified.

To reproduce the relevant read-only checks, set the intended AWS region in the approved terminal:

```sh
aws ssm describe-document --region YOUR_REGION --name EZDeploy --query Document.Name --output text
aws ssm describe-instance-information --region YOUR_REGION --filters 'Key=IamRole,Values=EZDeploy-server' --query 'InstanceInformationList[].[InstanceId,Name,PingStatus]' --output text
aws ssm describe-activations --region YOUR_REGION --query 'ActivationList[].DefaultInstanceName'
```

A missing document in a new account can be expected; AccessDenied is not. If an ordinary permission is missing, ask the administrator for only the appropriate setup permissions. A policy may restrict an entire region or service; use an already approved region, or ask the administrator to evaluate the documented requirements. Never move an existing workload without approval or remove an organization guardrail to get past a read. Before provisioning or applying, repeat the plan in the intended region and confirm all reads completed. The script also needs setup permissions to create resources and update the two dedicated roles; it does not grant those permissions to itself.

## The agent does not register or come online

A successful download is not proof of registration. In our Debian 13 rehearsal, the default installer selected an older agent whose package signature was rejected by the available verifier. Installing the distribution's GnuPG tooling and selecting AWS's current signed agent worked. Signature checks stayed enabled.

- Verify that the server is the intended x86-64 Debian/Ubuntu system, has required tooling (curl, Python 3, GnuPG and a working system clock), and can reach the AWS regional endpoints over outbound HTTPS. Confirm the activation was created in the same region.
- Use only the current official AWS [hybrid Linux registration instructions](https://docs.aws.amazon.com/systems-manager/latest/userguide/hybrid-multicloud-ssm-agent-install-linux.html) and [signature verification guidance](https://docs.aws.amazon.com/systems-manager/latest/userguide/verify-agent-signature.html). If the agent selection is stale, the documented `-version latest` option selects the current agent. Do not rename `ssm-setup-cli`, disable validation, downgrade blindly or install an untrusted package. If verification still fails, stop and investigate.
- Paste the activation line into the intended server only. The activation code is secret; do not paste it into AI chat, GitHub or logs. Inspect the installer's return status and message, not just the status of a subsequent cleanup command.
- On the actual Debian system, `systemctl is-active amazon-ssm-agent` is one local check. Other images may name the service differently. Check SSM managed node inventory from the correct account/region, including the registration count, the expected name, one and only one node, and its `Online` status. Use `bash setup.sh plan` to verify the intended managed ID, then set `MANAGED_NODE`. Don't close your setup access until recovery access and node identity are verified.
- Do not blindly create another activation or register a second node. If an existing activation is unused and valid, reuse it privately in accordance with the official procedure; if a registration was consumed or the state is ambiguous, resolve the existing identity first.

## Ten green permission checks, but the workflow hasn't run

`bash setup.sh check` simulates identity-based IAM decisions. It currently checks three allowed and seven denied operations. It does not issue a real GitHub token or prove that the exact trust conditions, effective permissions, runner environment and actual deployment all work together. Confirm the live authorized workflow end to end, then test wrong actor/repo/branch and prohibited target/command operations separately in a controlled environment. Don't weaken the trust or use long-lived AWS credentials to get a pass.

## A command says Pending or its deploy step is missing

Systems Manager commands are asynchronous. An early read of the deploy plugin may return `InvalidPluginName` or no invocation while the command is still being initialized. Use the existing command ID to inspect status with authorized read-only APIs and repeat the status check after the step exists; do not send the command again merely because the result isn't available yet. If polling times out, check command status and external website state before retrying. A cancelled GitHub workflow does not necessarily cancel an AWS command already dispatched.

## A broken release has rolled back

A temporary 503 can be normal during WordPress maintenance. In the December rehearsal the server reported 9.7 seconds of maintenance and an external request saw 503. That's an observed measurement, not a promised recovery time. The failed deployment should be reported as failed even if rollback succeeds.

Verify that the previous theme directory is active, the maintenance marker is no longer present when it belonged to EZ Deploy, the homepage and login load, and the actual served CSS/JS match the known-good release. Inspect the site visually as well. Check expected content, uploads and settings independently. A theme rollback is not database recovery; restore from backups when data is lost, using a separately tested restore procedure. The broken source commit is still in GitHub: revert or correct it on `main` through a reviewed change before starting another deployment. If recovery fails or can't be confirmed, stop automatic retries and use the verified recovery access/backup plan.
