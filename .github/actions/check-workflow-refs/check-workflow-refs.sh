#!/usr/bin/env bash
# usage: check-workflow-refs.sh <workflows-dir>
#
# GitHub resolves `uses:` only when a workflow is triggered, so a release
# workflow naming a file that a pin bump removed stays green until dispatch.
set -euo pipefail

DIR="${1:?workflows directory}"

refs="$(
  { grep -rhE --include='*.yml' --include='*.yaml' \
      "^[[:space:]]*(-[[:space:]]+)?uses:[[:space:]]*[\"']?[^./\$\"'[:space:]][^/[:space:]]*/[^/[:space:]]+/\.github/workflows/[^@[:space:]]+@" \
      "$DIR" || [ $? -eq 1 ]; } |
    sed -E "s/^[[:space:]]*(-[[:space:]]+)?uses:[[:space:]]*[\"']?//; s/[\"'[:space:]].*$//" |
    sort -u
)"

failed=0
for ref in $refs; do
  target="${ref%@*}"
  sha="${ref##*@}"
  IFS=/ read -r owner repo path <<<"$target"
  if ! err="$(gh api "repos/$owner/$repo/contents/$path?ref=$sha" --silent 2>&1)"; then
    failed=1
    if [[ "$err" == *"HTTP 404"* ]]; then
      echo "::error::$target does not exist at $sha"
    else
      echo "::error::could not check $ref: $err"
    fi
  fi
done

exit "$failed"
