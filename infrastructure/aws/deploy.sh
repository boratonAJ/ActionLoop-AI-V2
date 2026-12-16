#!/bin/bash
set -Eeuo pipefail
umask 077

bundle=${1:?Pass the extracted release bundle directory}
revision=${2:?Pass the release commit}
if [[ ! "$revision" =~ ^[0-9a-f]{40}$ ]]; then
    echo 'Invalid release commit.' >&2
    exit 2
fi
test -f /opt/actionloop/bootstrap-ready
exec 9>/opt/actionloop/deploy.lock
flock -n 9 || { echo 'Another deployment is running.' >&2; exit 1; }

state=/opt/actionloop/state
release=/opt/actionloop/releases/$revision
install -d -m 700 "$state" "$state/.local" "$state/models" "$state/config" "$release"
# These paths must never be supplied by a source archive.
for name in .env .env.connectors .local models credentials.local.txt config/email.env; do
    if [[ -e "$bundle/source/$name" || -L "$bundle/source/$name" ]]; then
        echo "Release contains forbidden state path: $name" >&2
        exit 1
    fi
done
cp -a "$bundle/source/." "$release/"
install -d -m 700 "$release/config"
for name in .env .env.connectors .local models credentials.local.txt config/email.env; do
    ln -sfn "$state/$name" "$release/$name"
done
python3 "$release/scripts/setup.py"
chmod 600 "$state/.env" "$state/.env.connectors" "$state/credentials.local.txt" "$state/.local/credentials.json" "$state/config/email.env"
if ! grep -qx 'ENVIRONMENT=local' "$state/.env" ||
   ! grep -qx 'DATA_MODE=synthetic' "$state/.env" ||
   ! grep -qx 'ENABLE_LIVE_AI=false' "$state/.env"; then
    echo 'This orchestrator only accepts an existing local-mode, synthetic, live-AI-disabled demo.' >&2
    exit 1
fi
export AWS_IMAGE_TAG="$revision"
docker load --input "$bundle/images.tar.gz"
dc=(docker compose --project-name actionloop-aws --project-directory "$release" --env-file "$release/.env"
    -f "$release/deployment/compose/docker-compose.yml" -f "$release/deployment/compose/compose.aws.yml")
"${dc[@]}" config --quiet
"${dc[@]}" pull db redis
# Stop writers before schema migrations; failed migrations require operator review.
"${dc[@]}" stop web api worker scheduler source-simulator
"${dc[@]}" up -d --wait --wait-timeout 180 db redis
"${dc[@]}" run --rm --no-deps --pull never initialize
"${dc[@]}" up -d --wait --wait-timeout 360 --no-deps --no-build --pull never source-simulator api
"${dc[@]}" up -d --wait --wait-timeout 360 --no-deps --no-build --pull never worker scheduler web
curl --fail --silent --show-error http://127.0.0.1:8080/api/health
printf '%s\n' "$revision" > "$release/.aws-image-tag"
ln -sfn "$release" /opt/actionloop/current.next
mv -Tf /opt/actionloop/current.next /opt/actionloop/current
echo 'Private demo is healthy. Use an authorized SSM port-forwarding session to access it.'
