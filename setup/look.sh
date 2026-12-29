#!/usr/bin/env bash
# Runs on the server and only looks. Finds what settings.env needs.
echo "Found on the server. Copy what's right into settings.env:"
find /var/www /opt/bitnami /srv /usr/share/nginx -maxdepth 4 -name wp-login.php 2>/dev/null | while read -r file; do
  folder=$(dirname "$file")
  echo "WP_FOLDER=$folder"
  for theme in "$folder"/wp-content/themes/*/; do [ -f "$theme/style.css" ] && echo "THEME=$(basename "$theme")"; done
done
if [ -x /opt/bitnami/ctlscript.sh ]; then
  echo 'RELOAD="/opt/bitnami/ctlscript.sh restart php-fpm"'
else
  # PHP runs either on its own (php-fpm) or inside Apache. Reload the one that runs it.
  php=$(systemctl list-units --type=service --state=running --no-legend 'php*fpm*' | awk '{print $1; exit}')
  echo "RELOAD=\"systemctl reload ${php:-apache2}\""
fi
