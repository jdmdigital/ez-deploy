#!/usr/bin/env bash
# Print the one-time registration line for the intended Debian/Ubuntu x86-64 server.
# Keep the leading space, preserve the AWS installer filename, and remove its
# temporary directory without masking a failed download/installer.
print_registration() {
  local region=$1 id=$2 code=$3
  local endpoint="https://amazon-ssm-$region.s3.$region.amazonaws.com/latest/debian_amd64/ssm-setup-cli"
  printf ' (umask 077; d=$(mktemp -d) || exit; trap %q EXIT; curl -fsS %q -o "$d/ssm-setup-cli" && chmod +x "$d/ssm-setup-cli" && sudo "$d/ssm-setup-cli" -register -version latest -activation-id %q -activation-code %q -region %q)\n' \
    'status=$?; sudo rm -rf -- "$d" || :; exit "$status"' "$endpoint" "$id" "$code" "$region"
}
