#!/bin/sh
# Gateway start: take the host name from SPM_PUBLIC_URL and let the nginx image render
# /etc/nginx/templates/default.conf.template with it (NGINX_ENVSUBST_FILTER=^SPM_).
# The gateway then answers only requests whose Host is that name (see nginx.conf.template).
# Run through `sh` by compose, so the file needs no executable bit.
set -eu

: "${SPM_PUBLIC_URL:?SPM_PUBLIC_URL is not set (see .env)}"

# scheme://[user@]host[:port][/path] -> host, lower case
host="$(printf '%s' "$SPM_PUBLIC_URL" \
  | sed -E 's|^[A-Za-z][A-Za-z0-9+.-]*://||; s|[/?#].*$||; s|^.*@||; s|:[0-9]+$||' \
  | tr 'A-Z' 'a-z')"

case "$host" in
  "" | *[!a-z0-9.-]*)
    echo "gateway: cannot take a host name from SPM_PUBLIC_URL='$SPM_PUBLIC_URL'" >&2
    exit 1
    ;;
esac

export SPM_PUBLIC_HOST="$host"
echo "gateway: serving the system only for Host '$SPM_PUBLIC_HOST' (from SPM_PUBLIC_URL); other hosts get 421"
exec /docker-entrypoint.sh nginx -g 'daemon off;'
