#!/usr/bin/env bash
# Run the database setup job with a given image and wait for its result.
# Usage: run_setup_job.sh <resource-group> <job> <image>
set -euo pipefail
group="$1" job="$2" image="$3"

az containerapp job update -g "$group" -n "$job" --image "$image" --output none
execution=$(az containerapp job start -g "$group" -n "$job" --query name --output tsv)
echo "Started $execution"

for _ in $(seq 90); do
  status=$(az containerapp job execution show -g "$group" -n "$job" \
    --job-execution-name "$execution" --query properties.status --output tsv)
  case "$status" in
    Succeeded) echo "Database ready"; exit 0 ;;
    Failed | Stopped | Degraded) echo "Setup job: $status"; exit 1 ;;
  esac
  sleep 10
done
echo "The setup job is still running after 15 minutes"
exit 1
