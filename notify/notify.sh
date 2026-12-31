#!/usr/bin/env bash
# Sends the result of a workflow to ntfy.
set -euo pipefail

case "$STATUS" in
  success)
    title="Build & Deploy Success"
    priority="default"
    tags="green_circle"
    message="Arcane deployment triggered."
    ;;
  failure)
    title="Build & Deploy Failed"
    priority="high"
    tags="red_circle"
    message="Build or deployment failed."
    ;;
  *)
    echo "::error::status must be success or failure, not '$STATUS'."
    exit 1
    ;;
esac

if [[ -z "${NTFY_URL:-}" ]]; then
  echo "The ntfy URL is not set; skipping the notification."
  exit 0
fi

title="${TITLE:-$title}"
tags="${TAGS:-$tags}"
message="${MESSAGE:-$message}"
app_url="${APP_URL:-}"
app_url="${app_url%/}"

icon_url="${ICON_URL:-}"
if [[ -z "$icon_url" && -n "$app_url" ]]; then
  icon_url="$app_url/icon-512.png"
fi

if [[ "$STATUS" == "failure" ]]; then
  link_label="View Logs"
  link_url="$RUN_URL"
else
  link_label="${LINK_LABEL:-Open ${APP_NAME:-App}}"
  link_url="${LINK_URL:-$app_url}"
fi

# After a failure it is not known which images were pushed, so none are listed.
body=""
if [[ "$STATUS" == "success" ]]; then
  while IFS= read -r image; do
    if [[ -n "$image" ]]; then
      body+="Image: $image"$'\n'
    fi
  done <<<"${IMAGES:-}"
fi
body+="$message"

if [[ "${STARTED_AT:-}" =~ ^[0-9]+$ ]]; then
  seconds=$(($(date +%s) - STARTED_AT))
  body+=$'\n'"Duration: $((seconds / 60))m $((seconds % 60))s"
fi
if [[ "$STATUS" == "failure" ]]; then
  body+=$'\n'"Check GitHub Actions logs for details."
fi

args=(-fsS --max-time 30 -o /dev/null -H "Title: $title" -H "Priority: $priority" -H "Tags: $tags")
if [[ -n "$icon_url" ]]; then
  args+=(-H "Icon: $icon_url")
fi
if [[ -n "$link_url" ]]; then
  args+=(-H "Actions: view, $link_label, $link_url")
fi

if curl "${args[@]}" --data-binary @- "$NTFY_URL" <<<"$body"; then
  echo "Sent the notification."
else
  echo "::warning::The notification could not be sent."
fi
