#!/usr/bin/env bash
# Promote a finished bake: it becomes the island the browser shows.
#   usage (in tools/island):  bash promote.sh S:/jweb-island/exp/NAME
#
# Disks (home/HANDOFF.md, "Disks"): bakes run on S: (scratch); the promoted bake
# lives on T: at T:/jweb-island/current, which tools/island/out links to (a
# junction), so build-tiles, check and ecology read it unchanged. The bake it
# replaces is kept, moved to T:/jweb-island/promoted/<its name>.
# No rollback of the browser: it carries the latest bake (ISLAND.md).
set -e
SRC=${1:?usage: promote.sh SRC}
NAME=$(basename "$SRC")
CUR=/t/jweb-island/current
cd "$(dirname "$0")"
[ -d "$SRC" ] || { echo "no bake at $SRC"; exit 1; }
[ -f "$SRC/volume.npz" ] || { echo "$SRC has no volume.npz: not a finished bake"; exit 1; }
# keep the outgoing bake (same disk: a rename)
if [ -d "$CUR" ]; then
  OLD=$(cat "$CUR/PROMOTED.txt" 2>/dev/null || echo "before-$NAME")
  DEST=/t/jweb-island/promoted/$OLD
  [ -e "$DEST" ] && DEST="$DEST-$(date +%Y%m%d-%H%M)"
  mv "$CUR" "$DEST"
  echo "previous bake ($OLD) kept at $DEST"
fi
mkdir -p "$CUR"
# the bake's files, and of its folders only the volume's (the rest are experiments' leftovers)
for f in $(ls "$SRC"); do
  [ -d "$SRC/$f" ] && [ "$f" != volume-cache ] && [ "$f" != volume-prep ] && continue
  cp -r "$SRC/$f" "$CUR/$f"
done
# check.py's history runs across promotions
[ -n "$DEST" ] && [ -f "$DEST/metrics-history.jsonl" ] && cp "$DEST/metrics-history.jsonl" "$CUR/"
mkdir -p "$CUR/ecology"
for f in covers.png ecology.npz fields.png light.npz metrics.json surface.bin; do [ -e "$SRC/$f" ] && cp "$SRC/$f" "$CUR/ecology/$f"; done
echo "$NAME" > "$CUR/PROMOTED.txt"
python build-tiles.py > out/tiles-run.log 2>&1
python check.py > out/check.log 2>&1
grep -i "warn" out/tiles-run.log || true
tail -1 out/tiles-run.log
grep "vs previous\|rivers \|failures\|FAIL" out/check.log || true
