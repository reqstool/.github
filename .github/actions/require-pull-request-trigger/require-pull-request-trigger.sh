#!/usr/bin/env bash
set -euo pipefail

EVENT="${1-}"

case "$EVENT" in
  pull_request | push | workflow_dispatch | schedule | merge_group)
    ;;
  *)
    echo "::error::Called from '$EVENT'. Use pull_request, never pull_request_target or workflow_run."
    exit 1
    ;;
esac
