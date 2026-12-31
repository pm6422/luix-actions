#!/usr/bin/env bash
# Triggers the Arcane webhook and waits for the icon of the app.
set -euo pipefail

if [[ -z "${ARCANE_WEBHOOK_URL:-}" ]]; then
  echo "The webhook URL is not set; skipping the deployment."
  exit 0
fi

echo "Triggering the Arcane webhook..."
curl -fsS --max-time 60 -X POST "$ARCANE_WEBHOOK_URL"
echo

if [[ -z "${APP_URL:-}" ]]; then
  exit 0
fi

# The phone loads the icon as soon as the notification arrives, so the app must be back by then.
echo "Waiting for the app..."
sleep "${FIRST_WAIT:-5}"
for _ in $(seq 1 "${ATTEMPTS:-15}"); do
  if curl -fsS -o /dev/null --max-time 3 "${APP_URL%/}/icon-512.png"; then
    echo "The app is ready."
    exit 0
  fi
  sleep "${RETRY_WAIT:-2}"
done
echo "::warning::The app did not answer in time after the deployment was triggered."
