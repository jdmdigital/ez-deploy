#!/usr/bin/env bash
# Sets up EZ Deploy in AWS. Run it in AWS CloudShell, in this folder, with settings.env filled in.
#   bash setup.sh           Creates what's missing and tells you the next step. Safe to run again, and the way to apply a change.
#   bash setup.sh convert   Moves your live theme into a release folder. Once, after a snapshot.
#   bash setup.sh check     Shows that GitHub's role can do its one job and nothing else.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
stop() { echo "STOPPED: $*" >&2; exit 1; }
[[ -f settings.env ]] || stop "Copy settings.example.env to settings.env and fill it in first."
# shellcheck source=settings.example.env
source settings.env
export AWS_REGION AWS_DEFAULT_REGION=$AWS_REGION AWS_PAGER=
[[ $REPO =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ && $REPO_ID =~ ^[0-9]+$ && $OWNER_ID =~ ^[0-9]+$ && $ACTOR_ID =~ ^[0-9]+$ ]] || stop "Fill in the four GitHub lines in settings.env. The first EZ Deploy run prints them."
[[ $SITE_HOST =~ ^[A-Za-z0-9.-]+$ ]] || stop "SITE_HOST should look like www.example.com."
[[ " $PAGES " == *" / "* ]] || stop "PAGES has to include the homepage, which is /."
account=$(aws sts get-caller-identity --query Account --output text)
bucket=ez-deploy-$account-$AWS_REGION document=EZDeploy github=EZDeploy-github server=EZDeploy-server
github_arn=arn:aws:iam::$account:role/$github

find_node() { aws ssm describe-instance-information --filters "Key=IamRole,Values=$server" --query 'InstanceInformationList[?PingStatus==`Online`].InstanceId' --output text; }

# Runs a script on the server as an administrator, waits, and shows what it said.
on_server() {
  local id status
  id=$(aws ssm send-command --document-name AWS-RunShellScript --instance-ids "$node" --timeout-seconds 60 \
    --parameters "$(jq -n --arg s "$1" '{commands: ["bash <<\u0027EZ\u0027", $s, "EZ"]}')" --query Command.CommandId --output text)
  for _ in {1..60}; do
    sleep 2
    status=$(aws ssm get-command-invocation --command-id "$id" --instance-id "$node" --query Status --output text 2>/dev/null) || status=Pending
    [[ $status == Pending || $status == InProgress || $status == Delayed ]] || break
  done
  aws ssm get-command-invocation --command-id "$id" --instance-id "$node" --query '[StandardOutputContent,StandardErrorContent]' --output text
  [[ $status == Success ]]
}

put_role() { # name, trust, policy
  aws iam get-role --role-name "$1" &>/dev/null || aws iam create-role --role-name "$1" --assume-role-policy-document "$2" >/dev/null
  aws iam update-assume-role-policy --role-name "$1" --policy-document "$2"
  aws iam put-role-policy --role-name "$1" --policy-name ez-deploy --policy-document "$3"
}

if [[ ${1:-} == convert ]]; then
  node=$(find_node); [[ $node == mi-* ]] || stop "The server isn't connected. Run bash setup.sh first."
  [[ -n $WP_FOLDER && -n $THEME && -n $RELOAD ]] || stop "Fill in WP_FOLDER, THEME and RELOAD first."
  echo "This changes your live site: $THEME on $SITE_HOST becomes a link to a release folder. It takes a moment, and goes back by itself if the homepage breaks."
  read -rp "Take a snapshot of the server in Lightsail first. When it's ready, type the theme's name to go ahead: " answer
  [[ $answer == "$THEME" ]] || stop "Nothing was changed."
  on_server "$(printf 'WP_FOLDER=%q THEME=%q SITE_HOST=%q RELOAD=%q\n' "$WP_FOLDER" "$THEME" "$SITE_HOST" "$RELOAD"; cat convert.sh)"
  exit
fi

if [[ ${1:-} == check ]]; then
  node=$(find_node); [[ $node == mi-* ]] || stop "The server isn't connected. Run bash setup.sh first."
  ssm=arn:aws:ssm:$AWS_REGION failed=
  try() { # what should happen, what it is, action, resource
    local said
    said=$(aws iam simulate-principal-policy --policy-source-arn "$github_arn" --action-names "$3" --resource-arns "$4" \
      --context-entries "ContextKeyName=aws:RequestedRegion,ContextKeyValues=$AWS_REGION,ContextKeyType=string" --query 'EvaluationResults[0].EvalDecision' --output text)
    if [[ $1 == yes && $said == allowed || $1 == no && $said == *Deny ]]; then echo "ok     $1  $2"; else echo "WRONG  $1  $2 ($said)"; failed=1; fi
  }
  try yes "Upload a package" s3:PutObject "arn:aws:s3:::$bucket/theme/x.tgz"
  try yes "Run the deploy command" ssm:SendCommand "$ssm:$account:document/$document"
  try yes "Run it on this server" ssm:SendCommand "$ssm:$account:managed-instance/$node"
  try no "Run any command it likes" ssm:SendCommand "$ssm::document/AWS-RunShellScript"
  try no "Reach another server" ssm:SendCommand "$ssm:$account:managed-instance/mi-00000000000000000"
  try no "Change the deploy command" ssm:UpdateDocument "$ssm:$account:document/$document"
  try no "Read the packages" s3:GetObject "arn:aws:s3:::$bucket/theme/x.tgz"
  try no "Open a shell on the server" ssm:StartSession "$ssm:$account:managed-instance/$node"
  try no "Open the firewall" lightsail:OpenInstancePublicPorts "*"
  try no "Give itself more permission" iam:PutRolePolicy "$github_arn"
  [[ -z $failed ]] || stop "Something above isn't what it should be."
  echo "This is a simulation. A real run from another branch or another person is the final test."
  exit
fi
[[ -z ${1:-} ]] || stop "I know: bash setup.sh, bash setup.sh convert, and bash setup.sh check."

# A private bucket. Packages are only needed for a moment, and leave after 30 days.
if ! aws s3api head-bucket --bucket "$bucket" &>/dev/null; then
  place=(--create-bucket-configuration "LocationConstraint=$AWS_REGION")
  [[ $AWS_REGION != us-east-1 ]] || place=() # The one region that refuses its own name here.
  aws s3api create-bucket --bucket "$bucket" "${place[@]}" >/dev/null
fi
aws s3api put-public-access-block --bucket "$bucket" --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-lifecycle-configuration --bucket "$bucket" --lifecycle-configuration '{"Rules":[{"ID":"old-packages","Status":"Enabled","Filter":{"Prefix":""},"Expiration":{"Days":30}}]}' >/dev/null
aws s3api put-bucket-policy --bucket "$bucket" --policy "$(jq -n --arg b "arn:aws:s3:::$bucket" '{Version:"2012-10-17",Statement:[{Effect:"Deny",Principal:"*",Action:"s3:*",Resource:[$b,$b+"/*"],Condition:{Bool:{"aws:SecureTransport":"false"}}}]}')"
echo "ok  Private bucket"

# What the server may do: receive commands, report back, and read packages. Amazon's ready-made policy also reads every stored parameter and opens shells.
put_role "$server" "$(jq -n --arg a "$account" --arg r "$AWS_REGION" '{Version:"2012-10-17",Statement:[{Effect:"Allow",Principal:{Service:"ssm.amazonaws.com"},Action:"sts:AssumeRole",
    Condition:{StringEquals:{"aws:SourceAccount":$a},ArnLike:{"aws:SourceArn":"arn:aws:ssm:\($r):\($a):*"}}}]}')" \
  "$(jq -n --arg b "$bucket" '{Version:"2012-10-17",Statement:[
    {Effect:"Allow",Resource:"*",Action:["ssm:UpdateInstanceInformation","ssm:ListAssociations","ssm:ListInstanceAssociations","ssmmessages:CreateControlChannel","ssmmessages:OpenControlChannel",
      "ec2messages:AcknowledgeMessage","ec2messages:DeleteMessage","ec2messages:FailMessage","ec2messages:GetEndpoint","ec2messages:GetMessages","ec2messages:SendReply"]},
    {Effect:"Allow",Action:"s3:GetObject",Resource:"arn:aws:s3:::\($b)/theme/*"}]}')"
echo "ok  The server's role"

node=$(find_node)
if [[ $node != mi-* ]]; then
  [[ -z $node ]] || stop "More than one server uses this role: $node"
  sleep "${EZ_WAIT:-15}" # New roles take a moment to be usable.
  read -r id code < <(aws ssm create-activation --default-instance-name "$SITE_HOST" --iam-role "$server" --registration-limit 1 --query '[ActivationId,ActivationCode]' --output text)
  echo
  echo "NEXT: connect the server. In Lightsail, open your server and click Connect using SSH. Paste this whole line there:"
  echo
  # The space in front keeps the line out of the server's command history. The installer checks Amazon's signature itself, and fails if it's renamed.
  echo " d=\$(mktemp -d) && curl -fsS https://amazon-ssm-$AWS_REGION.s3.$AWS_REGION.amazonaws.com/latest/debian_amd64/ssm-setup-cli -o \$d/ssm-setup-cli && chmod +x \$d/ssm-setup-cli && sudo \$d/ssm-setup-cli -register -activation-id $id -activation-code $code -region $AWS_REGION; sudo rm -rf \$d"
  echo
  echo "That line holds a secret that works once, within 24 hours. Don't share it or paste it into a chat. Then run bash setup.sh again."
  exit
fi
[[ $node != *[[:space:]]* ]] || stop "More than one server uses this role: $node"
echo "ok  The server is connected: $node"

if [[ -z $WP_FOLDER || -z $THEME || -z $RELOAD ]]; then
  echo; on_server "$(cat look.sh)"
  echo "NEXT: fill those in, then run bash setup.sh again. THEME is the one you deploy, and it has to be active."
  exit
fi

# The deploy command. GitHub fills in a commit and a checksum, and nothing else.
settings=$(jq -nc --arg wp "$WP_FOLDER" --arg host "$SITE_HOST" --arg theme "$THEME" --arg pages "$PAGES" --arg reload "$RELOAD" '{wp_folder: $wp, site_host: $host, theme: $theme, pages: $pages, reload: $reload}')
content=$(jq -n --rawfile code server.py --arg settings "$settings" --arg url "https://s3.$AWS_REGION.amazonaws.com/$bucket/theme/" '{
  schemaVersion: "2.2", description: "Deploys one WordPress theme. Made by setup.sh.",
  parameters: {commit: {type: "String", allowedPattern: "^[0-9a-f]{40}$"}, checksum: {type: "String", allowedPattern: "^[0-9a-f]{64}$"}},
  mainSteps: [
    # The slash at the end matters. Without it, the agent names the file after the folder.
    {action: "aws:downloadContent", name: "download", inputs: {sourceType: "S3", sourceInfo: ({path: ($url + "{{ commit }}-{{ checksum }}.tgz")} | tojson), destinationPath: "/var/lib/ez-deploy/"}},
    {action: "aws:runShellScript", name: "deploy", precondition: {StringEquals: ["platformType", "Linux"]}, inputs: {timeoutSeconds: "300", runCommand:
      (["python3 - \($settings | @sh) {{ commit }} {{ checksum }} /var/lib/ez-deploy/{{ commit }}-{{ checksum }}.tgz <<\u0027EZ\u0027"] + ($code | rtrimstr("\n") | split("\n")) + ["EZ"])}}]}')
if aws ssm describe-document --name "$document" &>/dev/null; then
  if new=$(aws ssm update-document --name "$document" --document-version '$LATEST' --content "$content" --query DocumentDescription.DocumentVersion --output text 2>/tmp/ez-update); then
    aws ssm update-document-default-version --name "$document" --document-version "$new" >/dev/null
  else
    grep -q DuplicateDocumentContent /tmp/ez-update || { cat /tmp/ez-update >&2; exit 1; }
  fi
else
  aws ssm create-document --name "$document" --document-type Command --content "$content" >/dev/null
fi
echo "ok  The deploy command"

# GitHub signs in with a pass that expires within the hour. AWS checks the repo, the person, the branch and the workflow file.
[[ $(aws iam list-open-id-connect-providers --query 'OpenIDConnectProviderList[].Arn' --output text) == *token.actions.githubusercontent.com* ]] \
  || aws iam create-open-id-connect-provider --url https://token.actions.githubusercontent.com --client-id-list sts.amazonaws.com >/dev/null
# The docs describe job_workflow_ref for reusable workflows only, but GitHub sends it for every workflow. Seven repos have deployed with this rule.
# Repos made after July 15, 2026 have ID numbers in their sign-in name. Older ones don't. Both are listed, and the repo's ID is checked either way.
put_role "$github" "$(jq -n --arg a "$account" --arg repo "$REPO" --arg rid "$REPO_ID" --arg oid "$OWNER_ID" --arg actor "$ACTOR_ID" '
    ($repo | split("/")) as [$o, $r] | "token.actions.githubusercontent.com" as $g | {Version:"2012-10-17",Statement:[{
    Effect:"Allow", Action:"sts:AssumeRoleWithWebIdentity", Principal:{Federated:"arn:aws:iam::\($a):oidc-provider/\($g)"},
    Condition:{StringEquals:{($g+":aud"):"sts.amazonaws.com",($g+":repository_id"):$rid,($g+":actor_id"):$actor,
      ($g+":sub"):["repo:\($o)@\($oid)/\($r)@\($rid):ref:refs/heads/main","repo:\($repo):ref:refs/heads/main"],
      ($g+":job_workflow_ref"):"\($repo)/.github/workflows/ez-deploy.yml@refs/heads/main"}}}]}')" \
  "$(jq -n --arg a "$account" --arg r "$AWS_REGION" --arg b "$bucket" --arg d "$document" --arg n "$node" '{Version:"2012-10-17",Statement:[
    {Effect:"Allow",Action:"s3:PutObject",Resource:"arn:aws:s3:::\($b)/theme/*"},
    {Effect:"Allow",Action:"ssm:SendCommand",Resource:["arn:aws:ssm:\($r):\($a):document/\($d)","arn:aws:ssm:\($r):\($a):managed-instance/\($n)"]},
    {Effect:"Allow",Action:"ssm:GetCommandInvocation",Resource:"*"}]}')"
echo "ok  GitHub's role"
cat <<END

NEXT, if you haven't yet:
1. In your GitHub repo, open Settings > Secrets and variables > Actions, and add three secrets. They aren't passwords, but there's no reason to publish them.
   EZ_DEPLOY_ACCOUNT  $account
   EZ_DEPLOY_REGION   $AWS_REGION
   EZ_DEPLOY_SERVER   $node
2. bash setup.sh check
3. bash setup.sh convert
END
