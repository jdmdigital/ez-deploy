#!/usr/bin/env bash
# Runs on the server, once. Moves the live theme into a release folder and leaves a link in its place. setup.sh fills in the first line.
set -euo pipefail
umask 022
live=$WP_FOLDER/wp-content/themes/$THEME root=${EZ_ROOT:-/srv/ez-deploy}/$THEME
page=$(mktemp)
# The status, then how often the page mentions the theme. WordPress answers 200 with a blank page when it can't read a theme.
answer() {
  curl -sk -m 15 -o "$page" -w '%{http_code}' --resolve "$SITE_HOST:443:127.0.0.1" "https://$SITE_HOST/?ez-deploy=$RANDOM" || true
  grep -q '</html>' "$page" || printf ', but the page is not complete'
  printf ' (%s)' "$(grep -o "/themes/$THEME/" "$page" | wc -l)"
}
if [[ -L $live ]]; then echo "Already converted: $THEME is a link."; exit 0; fi
[[ -f $live/style.css ]] || { echo "STOPPED: there is no theme called $THEME."; exit 1; }
[[ ! -e $root ]] || { echo "STOPPED: $root is already there. Look at it first."; exit 1; }
before=$(answer)
[[ $before == '200 ('* ]] || { echo "STOPPED: the homepage answers $before instead of 200, so there's no way to tell if this works. Is SITE_HOST right?"; exit 1; }
[[ $before != '200 (0)' ]] || { echo "STOPPED: the homepage loads nothing from $THEME. Is that the active theme?"; exit 1; }
mkdir -p "$root"
cp -a "$live" "$root/before-ez-deploy"
chown -R root:root "$root" # Nothing on the website can change the theme's code anymore. Only a deploy can.
chmod -R u=rwX,go=rX "$root"
diff -r "$live" "$root/before-ez-deploy"
ln -s "$root/before-ez-deploy" "$root/current"
back() { rm -f "$live"; mv "$live.original" "$live"; $RELOAD || true; mv "$root" "$root-failed-$(date +%s)"; echo "STOPPED: $1 The theme is back the way it was."; exit 1; }
mv "$live" "$live.original"
ln -s "$root/current" "$live" || back "The link couldn't be made."
$RELOAD || back "The reload command failed."
sleep 2
after=$(answer)
[[ $after == "$before" ]] || back "The homepage went from $before to $after."
mv "$live.original" "$root/original"
echo "Done. $THEME now runs from $root. The original is in $root/original."
