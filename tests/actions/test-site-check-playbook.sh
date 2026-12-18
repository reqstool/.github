#!/usr/bin/env bash
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPT="$ROOT/.github/actions/point-playbook-at-checkout/point-playbook-at-checkout.sh"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

pass=0
fail=0

check() {
  local desc="$1" want="$2" got="$3"
  if [ "$got" = "$want" ]; then
    pass=$((pass + 1))
  else
    fail=$((fail + 1))
    echo "FAIL: $desc"
    echo "      expected: $want"
    echo "      got:      $got"
  fi
}

write_playbook() {
  cat >"$1" <<'YAML'
content:
  sources:
    - url: ./../
      branches: HEAD
      start_path: docs
    - url: https://github.com/reqstool/reqstool-client
      branches: HEAD
      start_path: docs
    - url: https://github.com/reqstool/reqstool-ai
      branches: HEAD
      start_path: docs
YAML
}

PB="$TMP/playbook.yml"
write_playbook "$PB"
"$SCRIPT" "$PB" "https://github.com/reqstool/reqstool-ai" "/work/ai" >/dev/null 2>&1
check "matching source points at the checkout" "/work/ai" \
  "$(yq '.content.sources[] | select(.start_path == "docs") | select(.url == "/work/ai") | .url' "$PB")"
check "matching source keeps branches HEAD" "HEAD" \
  "$(yq '.content.sources[] | select(.url == "/work/ai") | .branches' "$PB")"
check "other sources are untouched" "https://github.com/reqstool/reqstool-client" \
  "$(yq '.content.sources[1].url' "$PB")"
check "source count is unchanged" "3" "$(yq '.content.sources | length' "$PB")"

write_playbook "$PB"
"$SCRIPT" "$PB" "https://github.com/reqstool/.github" "/work/x" >/dev/null 2>&1
check "a repository absent from the playbook is rejected" "1" "$?"

write_playbook "$PB"
cp "$PB" "$TMP/before.yml"
"$SCRIPT" "$PB" "https://github.com/reqstool/.github" "/work/x" >/dev/null 2>&1
check "a rejected run leaves the playbook unchanged" "" "$(diff "$TMP/before.yml" "$PB")"

write_playbook "$PB"
yq -i '.content.sources += [{"url": "https://github.com/reqstool/reqstool-ai", "branches": "main", "start_path": "other"}]' "$PB"
"$SCRIPT" "$PB" "https://github.com/reqstool/reqstool-ai" "/work/ai" >/dev/null 2>&1
check "a repository listed twice is rejected" "1" "$?"

echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
