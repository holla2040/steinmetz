#!/usr/bin/env bash
# Run Fusion's dialogs for a new 3D model. Git Bash, from the repo root, Fusion in front, nobody at the mouse.
#
#   model_ui.sh start NAME            open the footprint and its Save dialog, screenshot to $OUT/save.png.
#                                     LOOK: right name, and Location ends in the 3D model folder?
#   model_ui.sh ref                   the Location in save.png is right: later ones must look the same
#   model_ui.sh save NAME             press Save and wait for the empty 3D editor. Then draw: package_model.py
#   model_ui.sh finish NAME           press Finish, answer both dialogs, wait for the library
#   model_ui.sh same                  compare save.png with the reference. Exit 0 = same folder
#
# Needs: LIB (library name), OUT (folder for pictures), FINISH="X Y" (screen position of the green Finish tick, from
# a screenshot of the 3D editor; it moves when the window or the data panel does), and the Content Manager on its
# Footprints tab. Exit 0 = worked. Chain several only after the first one went through and its model looked right.
set -u
: "${LIB:?}" "${OUT:?}"; H=.claude/skills/fusion-library-part; P=.venv/Scripts/python; [ -x $P ] || P=python
ui() { pwsh -NoProfile -File $H/fusion-ui.ps1 "$@"; }
has() { ui -Do wins | grep -q "$1"; }
# The list marks the item open for editing as "NAME *" or "NAME*", it varies. Prints which; waits up to about 12 s.
opened() { local n; for _ in 1 2 3 4 5; do sleep 2
  n="$(ui -Do find -Type DataItem -Name "$1*" | awk -F' [|] ' -v a="$1 *" -v b="$1*" '$2 == a || $2 == b {print $2}')"
  [ -n "$n" ] && [ "$(echo "$n" | wc -l)" = 1 ] && { echo "$n"; return 0; }; done; return 1; }
until_has() { for _ in $(seq 1 "$2"); do has "$1" && return 0; sleep 1.5; done; return 1; }
shot() { read -r _ _ _ box < <(ui -Do wins | grep '| Save |' | tr '|' ' ' | sed 's/  */ /g'); ui -Do shot -Text "$(echo "$box" | tr -d ' ' | sed 's/x/,/')" -Out "$OUT/save.png" >/dev/null; }
case "${1:-}" in
 start) ui -Do wait -Max 10 >/dev/null || exit 1
  $P - "$LIB" "$2" <<'PY' || exit 1
import sys; sys.path[:0]=['src','.claude/skills/fusion-library-part']
from library_edit import Library
sys.exit(1 if Library(sys.argv[1]).commands("EDIT '%s.pac';" % sys.argv[2])[0]['status'] else 0)
PY
  item="$(opened "$2")" || { echo "$2 is not in the list, or not once"; exit 1; }
  ui -Do menu -Name "$item" -Type DataItem -Text 'Create New 3D Model' | tail -1
  until_has '| Save |' 8 || { echo "no Save dialog"; exit 1; }; sleep 1; shot; echo "look at $OUT/save.png";;
 ref) cp "$OUT/save.png" "$OUT/save_ref.png";;
 same) $P - "$OUT" <<'PY'
import sys
from PIL import Image, ImageChops
a, b = (Image.open(sys.argv[1] + n).convert('L') for n in ('/save.png', '/save_ref.png'))
w, h = a.size; box = (0, int(h * .40), int(w * .88), int(h * .60))        # the Location line, below the name
d = ImageChops.difference(a.crop(box), b.crop(box)) if a.size == b.size else None
n = sum(v > 40 for v in d.getdata()) if d else -1
print('location differs by %d pixels' % n); sys.exit(0 if 0 <= n < 20 else 1)
PY
 ;;
 save) ui -Do click -Name Save -Type Button | tail -1; until_has "| $2[* ]" 12 || { echo "the 3D editor did not open"; exit 1; }; sleep 2;;
 finish) has "| $2[* ]" || { echo "not in the 3D editor of $2"; exit 1; }; read -r x y <<<"${FINISH:?}"
  ui -Do clickxy -X "$x" -Y "$y" >/dev/null || exit 1; ui -Do savewait -Name "$2" -Text "$LIB" || { ui -Do wins; exit 1; }
  until_has "| $LIB" 25 || { echo "the library did not come back"; exit 1; }; sleep 2;;
 *) sed -n 2,20p "$0"; exit 2;;
esac
