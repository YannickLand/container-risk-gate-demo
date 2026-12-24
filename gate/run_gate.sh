#!/usr/bin/env bash
# Analyses the Compose files changed in a pull request with the published image and applies risk_gate.py.
# Environment: IMAGE (container image), FAIL_AT (risk level, default Significant), BASE_REF (base revision, default origin/main).
set -u
IMAGE="${IMAGE:?IMAGE must name the published container image}"
FAIL_AT="${FAIL_AT:-Significant}"
BASE_REF="${BASE_REF:-origin/main}"
WORK="$(mktemp -d)"
status=0
analyse() {  # analyse <compose file> <output json>; the tool's exit status reports errors only
  docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/work:ro" -v "$WORK:/out" --entrypoint python "$IMAGE" -c \
    "from factsheet.cli import cli; cli()" generate-factsheet "/work/$1" -o "/out/$2" >/dev/null 2>"$WORK/$2.err"
}
files=$(git diff --name-only --diff-filter=ACMR "$BASE_REF"...HEAD -- '*compose*.yml' '*compose*.yaml')
if [ -z "$files" ]; then echo "No Compose file changed"; exit 0; fi
for f in $files; do
  n=$(echo "$f" | tr '/' '_')
  analyse "$f" "head_$n.json" || echo "tool exit status non-zero for $f"
  if git cat-file -e "$BASE_REF:$f" 2>/dev/null; then
    mkdir -p "$WORK/base_src/$(dirname "$f")"; git show "$BASE_REF:$f" > "$WORK/base_src/$f"
    docker run --rm --user "$(id -u):$(id -g)" -v "$WORK/base_src:/work:ro" -v "$WORK:/out" --entrypoint python "$IMAGE" -c \
      "from factsheet.cli import cli; cli()" generate-factsheet "/work/$f" -o "/out/base_$n.json" >/dev/null 2>&1 || true
    python3 "$(dirname "$0")/risk_gate.py" --fail-at "$FAIL_AT" --head "$WORK/head_$n.json" --base "$WORK/base_$n.json" --name "$f" || status=$?
  else
    python3 "$(dirname "$0")/risk_gate.py" --fail-at "$FAIL_AT" --head "$WORK/head_$n.json" --name "$f" || status=$?
  fi
done
exit $status
