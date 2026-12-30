# EZ Deploy

![A luminous green EZ button on a transparent enclosure filled with intricate wiring, vacuum tubes and electrical components.](docs/ez-deploy.jpg)

**Complicated under the hood. One click on the outside.**

Click **Run workflow** to deploy your WordPress theme. If the new version fails its checks, the server attempts to restore and verify the old one.

For one custom theme, in one GitHub repo, on one Amazon Lightsail server. This starter uses one installation per AWS account. It keeps no passwords or keys in GitHub, and GitHub never connects to your server.

> **Public beta — v0.1.0. Not ready for production.** This is a cleaned-up copy of what runs term13.com. The original has been through real deploys and real rollbacks. This copy has only been tested on a practice WordPress site with a pretend AWS. Before relying on it for a live website, validate deployment and recovery in a separate non-production environment. The [release validation checklist](VALIDATION.md) documents what has and hasn't been proven; it is intended for people testing the starter kit, not as a required teardown procedure for your own website. The Lightsail WordPress/Bitnami image has not yet been validated.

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
4. **Deploy.** The server installs the new theme next to the old one, switches, and tests your pages. If one fails, it switches back. Visitors see WordPress's maintenance page only when code changed, usually for a second or two.
5. **Report.** What happened, in English.

The server does step 4 independently of GitHub polling. If GitHub loses contact, inspect the site and the command result before retrying.

## What it doesn't do

- **Deploy anything but the theme.** No plugins, uploads, settings or WordPress updates.
- **Undo database changes, or back anything up.** Set up backups first, and practice restoring one.
- **Replace testing.** It knows whether pages load, not whether they're right.

## Setup

Allow an hour. You need a Lightsail server running Debian or Ubuntu with your site on HTTPS, and admin access to AWS and GitHub.

**1. Make your repo.** Copy this one, keep it **private**, and replace what's in `theme/` with your live theme. Make sure it's an exact match, because the first deploy replaces what's on the server.

**2. Get your numbers.** Run **Actions > EZ Deploy > Run workflow**. It stops on purpose and shows four lines. Copy `setup/settings.example.env` to `setup/settings.env`, and put them in, along with your region and site address.

**3. Plan, then connect the server.** Sign in to AWS, open CloudShell in your server's region, and upload the files in `setup/` (including your private `settings.env`). First run:

```sh
bash setup.sh plan
```

It only reads AWS inventory, identifies the account, region, repository and managed node, lists existing resources, and explains what setup would do and which costs are variable. It doesn't register a server, send a command, change a resource or promise a live cost quote. If the plan reports an unknown resource, resolve the read failure first. Verify the intended account and set `AWS_ACCOUNT` in `settings.env`.

Then run:

```sh
bash setup.sh
```

It asks you to confirm the account and region before it creates or updates anything. If you already have resources with these fixed names, confirm they belong to this installation; the script refuses to take over a GitHub role for another repository. You'll paste a registration line **only** into your intended Lightsail server in the confirmed account and region (never into an AI chat), then run `bash setup.sh plan` again. Verify the managed node's ID, name and online status, set `MANAGED_NODE`, and run setup again. Fill in the three additional settings it discovers for you, and run setup once more.

**4. Add three secrets to GitHub.** `setup.sh` prints them and says where they go.

**5. Check the permissions.** `bash setup.sh check` should say `ok` ten times.

**6. Convert the theme.** Take a Lightsail snapshot. When it's ready, run `bash setup.sh convert`. It moves your theme into a release folder and leaves a link in its place. The original is kept.

**7. Deploy twice.** First, change only the version number in `theme/style.css`. Then break the theme on purpose and watch it go back:

```php
add_action( 'wp_head', function () { broken_on_purpose(); } );
```

If you've only ever seen it work, you don't know what happens when it doesn't.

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
