#!/bin/sh
# Build the SPM images from this checkout (branch main) and publish them to Docker Hub.
# Run `docker login` first.
#   scripts/publish-images.sh 0.2.0 [docker.io/edwardgordin]
# Publishes <prefix>/spm-<service>:<version> and :latest. The prod branch runs these images.
set -eu
VERSION="${1:?version, e.g. 0.2.0}"
PREFIX="${2:-docker.io/edwardgordin}"
export SPM_IMAGE_PREFIX="$PREFIX" SPM_VERSION="$VERSION"
cd "$(dirname "$0")/.."

SERVICES="admin catalog shell mfe-market funds mfe-funds mfe-data mfe-admin"
IMAGES="spm-admin spm-catalog spm-web-shell spm-web-mfe-market spm-funds spm-web-mfe-funds spm-web-mfe-data spm-web-mfe-admin"

# one image at a time: parallel frontend builds need a lot of memory
for svc in $SERVICES; do
  docker compose build "$svc"
done
# shellcheck disable=SC2086
docker compose push $SERVICES
for img in $IMAGES; do
  docker tag "$PREFIX/$img:$VERSION" "$PREFIX/$img:latest"
  docker push "$PREFIX/$img:latest"
done
echo "Published $VERSION and latest to $PREFIX"
