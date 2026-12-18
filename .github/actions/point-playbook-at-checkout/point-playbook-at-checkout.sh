#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 3 ]; then
  echo "usage: point-playbook-at-checkout.sh <playbook> <source-url> <checkout-path>" >&2
  exit 2
fi

PLAYBOOK="$1"
SOURCE_URL="$2"
CHECKOUT="$3"
export SOURCE_URL CHECKOUT

matches="$(yq '[.content.sources[] | select(.url == strenv(SOURCE_URL))] | length' "$PLAYBOOK")"
if [ "$matches" != "1" ]; then
  echo "::error::$PLAYBOOK lists $SOURCE_URL $matches times; expected exactly once, so the site check would not build this change." >&2
  exit 1
fi

yq -i '(.content.sources[] | select(.url == strenv(SOURCE_URL))) |= (.url = strenv(CHECKOUT) | .branches = "HEAD")' "$PLAYBOOK"
