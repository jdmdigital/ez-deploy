# EZ Deploy

![A luminous green EZ button on a transparent enclosure filled with intricate wiring, vacuum tubes and electrical components.](docs/ez-deploy.jpg)

**Complicated under the hood. One click on the outside.**

Click **Run workflow** to deploy your WordPress theme. If the new version fails its checks, the server attempts to restore and verify the old one.

For one custom theme, in one GitHub repo, on one Amazon Lightsail server. This starter uses one installation per AWS account. It keeps no passwords or keys in GitHub, and GitHub never connects to your server.

> **Public beta — v0.1.0. Not ready for production.** This is a cleaned-up copy of what runs term13.com. The original has been through real deploys and real rollbacks. On December 30, 2026, this starter was rehearsed on a fresh Debian 13 Lightsail server with a real AWS deployment command: two theme updates and automatic recovery succeeded. GitHub-hosted runners never started, so **the complete GitHub Actions delivery and OIDC path remains unverified**. Before relying on it for a live website, validate the full workflow and recovery in a separate non-production environment. The [release validation checklist](VALIDATION.md) documents what has and hasn't been proven; it is intended for people testing the starter kit, not as a required teardown procedure for your own website. The Lightsail WordPress/Bitnami image has not yet been validated.

## The magic prompt

Have an AI that can help with AWS, GitHub and the command line? Copy and paste this into a fresh conversation. You don't need to know the jargon; you do need to understand and approve what your AI proposes.

> Act as my pragmatic systems engineer. I'd like to explore using EZ Deploy (https://github.com/jdmdigital/ez-deploy) to host and deploy my WordPress website. Read the README and VALIDATION.md before we begin.
>
> Start by asking me what my business does. Ask one question at a time, in plain English, to understand what my website needs, what data it handles and what would happen if it went offline. Don't assume that more infrastructure is better. If managed hosting or a simpler approach makes more sense, tell me.
>
> If EZ Deploy is a good fit, propose the smallest suitable Lightsail setup, explain what it will cost at current prices, and show me the trade-offs. Identify any existing resources and use the documented setup, beginning with its read-only plan. Keep my theme code in a private GitHub repository, separate from my WordPress content and data. Explain security, backups, recovery and the current beta limitations. Never ask me to paste passwords, access keys or registration codes into chat.
>
> Ask for my approval before creating billable resources, changing permissions, converting my theme or deploying to my live website. Verify that the installation and recovery process work before relying on them. Tell me what you tested, what you didn't, and what I will need to maintain. Don't quietly weaken security or add unnecessary services to get something working.
>
> If I don't understand something, explain it to me like I'm 12. We talk first, then we implement. Start by asking me: What's the business?

## How it works

```mermaid
flowchart LR
  You -- Run workflow --> GitHub
  GitHub -- "theme package" --> Bucket[Private bucket]
  GitHub -- "install this one" --> AWS[AWS Systems Manager]
  Server -- "anything for me?" --> AWS
  Server -- "get package" --> Bucket
```

1. **Permission.** AWS gives GitHub a pass that expires within the hour, and only for your account, your repo, `main`, and this workflow file.
2. **Checks.** PHP can read the files, and common secret and backup file types are rejected. Review your theme for credentials separately; this is not a secret scanner.
3. **Package.** The commit is added to the version, so `1.0.1` goes live as `1.0.1-1a2b3c4`.
4. **Deploy.** The server installs the new theme next to the old one, switches, and tests your pages. If one fails, it switches back. Code changes can require a temporary maintenance page (HTTP 503). In our rehearsal, a deliberately broken release was rolled back with 9.7 seconds of maintenance reported by the server; actual visitor downtime can vary.
5. **Report.** What happened, in English.

The server does step 4 independently of GitHub polling. If GitHub loses contact, inspect the site and the command result before retrying.

## What it doesn't do

- **Deploy anything but the theme.** No plugins, uploads, settings or WordPress updates.
- **Undo database changes, or back anything up.** Set up backups first, and practice restoring one.
- **Replace testing.** It knows whether pages load, not whether they're right.

## What the other robot found

We gave a fresh AI this repository and pretended to run a little birdhouse business. It recommended managed WordPress for the actual business. Good call. Then it tested EZ Deploy on a newly provisioned AWS server.

- **It deployed two versions.** A version change and a visible design change worked on a real WordPress site.
- **It broke one on purpose.** PHP syntax checks passed, but the homepage threw HTTP 500 at runtime. EZ Deploy restored the previous theme; the homepage and stylesheet matched their known-good copies byte for byte. The server recorded 9.7 seconds of maintenance.
- **Getting there exposed gaps.** The imported repo had Actions disabled, one AWS region was restricted by organization policy, and the initial SSM agent download failed signature verification. Starting from an empty account took more than simply running the setup script.
- **One part we didn't prove:** GitHub's runners stayed queued. An administrator delivered the exact commits through CloudShell to the real deployment command; no live GitHub identity or delivery was tested.

Read the [sanitized rehearsal report](docs/REHEARSAL.md). We use it to distinguish evidence from assumptions.

## Setup

Already have a working site on HTTPS on a Debian or Ubuntu **x86-64** Lightsail server, and administrative access to the intended AWS account and GitHub repository? Continue below. Starting from an empty account? Read the [first-site guide](docs/FIRST-SITE.md) first. Setting up WordPress, DNS or HTTPS, backups and AWS access is separate work; allow extra time for those steps, permissions checks, certificate validation and runner availability. There is no guaranteed one-hour setup.

**1. Make your repo.** Import or copy this one into a **private** repository (a normal private copy, not a public fork). Review the workflow before enabling Actions in the new repository, and replace what's in `theme/` with an exact match of the intended site's active custom theme. Never commit your configuration, database, uploads or secrets.

**2. Get your numbers.** In the new private repo, open **Actions**. Enable Actions if the imported copy has them disabled, then select **EZ Deploy > Run workflow** on `main`, as the intended deployer, with no deployment secrets set. When the Permission job actually runs, it stops on purpose and writes four lines to the run summary: `REPO`, `REPO_ID`, `OWNER_ID`, and `ACTOR_ID`. Copy `setup/settings.example.env` to `setup/settings.env` and fill those in with the intended region and website address. If the job stays queued, see [runner delays and identity discovery](docs/TROUBLESHOOTING.md#the-first-run-is-queued-or-actions-are-disabled). Cancel and verify any obsolete discovery run before adding secrets.

**3. Plan, then connect the server.** Sign in to AWS, open CloudShell in your server's region, and upload the files in `setup/` (including your private `settings.env`). First run:

```sh
bash setup.sh plan
```

It only reads AWS inventory, identifies the account, region, repository and managed node, lists existing resources, and explains what setup would do and which costs are variable. It doesn't register a server, send a command, change a resource or promise a live cost quote. If the plan reports an unknown resource, resolve the read failure first; an AWS organization policy can deny a call even to an account administrator. See [AWS permission and region troubleshooting](docs/TROUBLESHOOTING.md#aws-says-access-denied). Verify the intended account and set `AWS_ACCOUNT` in `settings.env`. If you do not yet have a server address, the [first-site guide](docs/FIRST-SITE.md#before-you-create-anything) explains a preliminary inventory-only plan.

Then run:

```sh
bash setup.sh
```

It asks you to confirm the account and region before it creates or updates anything. If you already have resources with these fixed names, confirm they belong to this installation; the script refuses to take over a GitHub role for another repository. You'll paste a registration line **only** into your intended Lightsail server in the confirmed account and region (never into an AI chat). Check that the installer succeeded, its signatures verified, and the agent is active. Run `bash setup.sh plan` again; verify exactly one intended managed node with the correct name and online status, set `MANAGED_NODE`, and run setup again. Fill in the three additional settings it discovers for you (`WP_FOLDER`, `THEME`, `RELOAD`), verify they match the actual site, and run setup once more. If the agent fails or doesn't come online, [diagnose registration](docs/TROUBLESHOOTING.md#the-agent-does-not-register-or-come-online) before closing your recovery access or retrying.

**4. Add three secrets to GitHub.** `setup.sh` prints the three repository Actions secret names and values in your private terminal. Add them under **Settings > Secrets and variables > Actions** on the intended private repo only. First ensure discovery and obsolete workflow runs are terminal. Never add long-lived AWS access keys.

**5. Check the permissions.** `bash setup.sh check` should say `ok` ten times (three expected allows and seven expected denials). These are **policy simulations**, not a live OIDC authentication test. A fresh authorized GitHub run and separate negative authorization drills in a test environment are still required to prove the complete workflow.

**6. Convert the theme.** Take a Lightsail snapshot and wait until it is available. Make a separate protected database and file backup, and test restoration to an isolated site rather than over the original. Capture homepage and stylesheet baselines, then run `bash setup.sh convert` with approval. It moves your theme into a release folder and leaves a link in its place. The original is kept. Verify the website and assets still load from outside the server.

**7. Rehearse deployments on a non-production site.** Start a fresh authorized run on `main`. First change only the version number in `theme/style.css`, then make a small visible change and compare the served stylesheet and page. Confirm the new version, homepage and login from a browser. Next deliberately introduce a runtime failure **only on the test site** (do not do this to a live business site):

```php
add_action( 'wp_head', function () { broken_on_purpose(); } );
```

Verify the workflow reports failure, the good release is restored, maintenance ends, and representative pages, CSS and any JS load correctly. The theme rollback does not fix the broken commit in GitHub: revert that commit through a reviewed change before another deployment. If you've only seen it work, you don't know what happens when it doesn't. If GitHub never acquires a runner, [diagnose the queue](docs/TROUBLESHOOTING.md#the-first-run-is-queued-or-actions-are-disabled); an administrator-only fallback is not a passing GitHub delivery test.

## Every change gets a new version

This is for people and AIs. Change `Version:` at the top of `theme/style.css` with every pull request, and use it for every style and script:

```php
wp_enqueue_style( 'my-theme', get_stylesheet_uri(), array(), wp_get_theme()->get( 'Version' ) );
```

Otherwise browsers keep showing visitors the old ones.

## Good to know

- **Go back to an older version:** if its original run still supports rerunning and you are its original authorized actor, choose **Re-run all jobs**; otherwise revert the change on `main` through a reviewed pull request and start a fresh EZ Deploy run. The server keeps the last 10 releases.
- **Change a setting, or `server.py`:** run `bash setup.sh` again. AWS keeps its own copy, so changing it in GitHub does nothing.
- **Page caches and CDNs:** the origin test checks all configured pages and expected theme asset versions in the HTML. It does not prove every linked file loads, or that visitors see the same page. Check from outside the server and clear caches as needed.
- **The theme becomes read-only.** The editor in WordPress can't change it, and neither can a hacked plugin. A theme that saves files in its own folder won't work.
- **If the server dies mid-deploy,** the maintenance page expires after 10 minutes, but the new theme may be live without a test. Look at the site, then deploy again.
- **A server restored from a snapshot** has to be connected again, or two servers share one identity.
- **Whoever controls your GitHub account can change your site.** Turn on two-factor authentication, protect `main` and review workflow changes. Partial reruns also check who requested the run; don't let an AI deploy without your approval.
- **Cost:** about $0.002 per deploy, plus pennies for the bucket. GitHub Actions has a free allowance. Prices are from December 2026.

## License

[MIT](LICENSE) — use it, adapt it, and share it. Provided as-is; the beta limits still apply. EZ Deploy is a project from [Term 13 Labs](https://term13.com/demos/).

## What's here

| File | What it is |
| --- | --- |
| `.github/workflows/ez-deploy.yml` | The button, the checks and the report |
| `setup/setup.sh` | Sets up AWS. Its comments explain each permission. |
| `setup/server.py` | What the server does |
| `setup/convert.sh`, `look.sh` | Used by `setup.sh` during setup |
| `theme/` | A tiny example. Yours goes here. |
| `tests/`, `check.yml` | Tests for the kit itself |
| `VALIDATION.md` | Real AWS rehearsal, negative tests, cleanup and release gates |
| [First-site guide](docs/FIRST-SITE.md) | Starting from an empty account or bare server |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | GitHub queues, AWS policies, agent registration, and recovery |
| [Rehearsal report](docs/REHEARSAL.md) | What the other robot actually demonstrated |
