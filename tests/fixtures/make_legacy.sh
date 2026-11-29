#!/bin/sh
# Make the old-file fixtures in tests/fixtures/legacy/ from older commits.
#
# For each commit: a git worktree beside the repository (the Flatpak's /tmp
# is private, so not there), make_legacy_fixture.py copied in and run with
# that commit's code under the Flatpak FreeCAD, memory capped, one at a time.
# Usage: tests/fixtures/make_legacy.sh [commit ...]
set -u
cd "$(dirname "$0")/../.."
REPO=$PWD
OUT=$REPO/tests/fixtures/legacy
WT=$(dirname "$REPO")/FreeCAD-Mortise-worktrees
CAP="systemd-run --user --scope -q -p MemoryMax=2G -p MemorySwapMax=0"
mkdir -p "$OUT" "$WT"
# step 3 (traditions), step 3 tying joints, step 4 braces, box frame,
# shop drawings with running dimensions, coupled roof, principal trusses,
# and the commit before the old-file audit
commits="${*:-882320b f9da647 20f7b4f 0d68d2b 8e5971f f919bca 2b54019 c602837}"
for c in $commits; do
  dir=$WT/$c
  [ -d "$dir" ] || git worktree add --detach "$dir" "$c" >/dev/null
  cp tests/fixtures/make_legacy_fixture.py "$dir/tests/fixtures/"
  echo "== $c"
  timeout 900 $CAP flatpak run --env=MORTISE_FIXTURE_OUT="$OUT" \
      --env=MORTISE_FIXTURE_TAG="$c" --command=FreeCADCmd org.freecad.FreeCAD \
      "$dir/tests/fixtures/make_legacy_fixture.py" >"$OUT/$c.stdout" 2>&1
  grep -E "FAILED|FIXTURE_OK|saved" "$OUT/$c.log"
  rm -f "$OUT/$c.stdout" "$OUT"/*.FCBak
  git worktree remove --force "$dir"
done
rmdir "$WT" 2>/dev/null
exit 0
