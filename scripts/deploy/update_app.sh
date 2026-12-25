#!/usr/bin/env bash
# Deploy an image to a container app and wait until it serves traffic. Azure
# keeps the previous revision serving until the new one is ready.
# Usage: update_app.sh <resource-group> <app> <image>
set -euo pipefail
group="$1" app="$2" image="$3"

revision=$(az containerapp update -g "$group" -n "$app" --image "$image" \
  --query properties.latestRevisionName --output tsv)
echo "Waiting for $revision"

for _ in $(seq 60); do
  ready=$(az containerapp show -g "$group" -n "$app" \
    --query properties.latestReadyRevisionName --output tsv)
  if [[ "$ready" == "$revision" ]]; then echo "$revision is ready"; exit 0; fi
  sleep 5
done
az containerapp revision show -g "$group" -n "$app" --revision "$revision" \
  --query "properties.{state:runningState,health:healthState,error:provisioningError}" || true
echo "$revision did not become ready; the previous revision still serves traffic"
exit 1
