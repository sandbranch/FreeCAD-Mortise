#!/bin/sh
# Run the FreeCAD-side tests against the Flatpak FreeCAD 1.1.4, one at a
# time, each capped at 2 GB of memory. Logs land in tests/out/.
#
# FreeCAD exits 0 even on uncaught exceptions, so each script writes a
# success marker line that is grepped here.
# The GUI test needs a real X server: Qt's offscreen platform in this
# Flatpak has no OpenGL and saveImage() hangs, so it runs under xvfb-run.
# Usage: tests/run_freecad_tests.sh [headless|joints|step3|tying|step4|frame|framing|cruck|german|japanese|modular|wagoya|chinese|lanna|square_rule|english_barn|dutch_barn|reciprocal|cape|cutlist|drawings|btlx|legacy|ifc|gui]
set -u
cd "$(dirname "$0")/.."
CAP="systemd-run --user --scope -q -p MemoryMax=2G -p MemorySwapMax=0"
which="${1:-all}"
status=0

if [ "$which" = all ] || [ "$which" = headless ]; then
  timeout 600 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_headless_test.py" >tests/out/fc_headless_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|Error|== [0-9]+ failed|MORTISE_" tests/out/fc_headless_test.txt
  grep -q MORTISE_HEADLESS_OK tests/out/fc_headless_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = joints ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_joints_test.py" >tests/out/fc_joints_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_joints_test.txt
  grep -q MORTISE_JOINTS_OK tests/out/fc_joints_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = step3 ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_step3_test.py" >tests/out/fc_step3_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_step3_test.txt
  grep -q MORTISE_STEP3_OK tests/out/fc_step3_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = tying ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_tying_test.py" >tests/out/fc_tying_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_tying_test.txt
  grep -q MORTISE_TYING_OK tests/out/fc_tying_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = step4 ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_step4_test.py" >tests/out/fc_step4_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_step4_test.txt
  grep -q MORTISE_STEP4_OK tests/out/fc_step4_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = frame ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_frame_test.py" >tests/out/fc_frame_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_frame_test.txt
  grep -q MORTISE_FRAME_OK tests/out/fc_frame_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = framing ]; then
  timeout 1500 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_framing_test.py" >tests/out/fc_framing_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_framing_test.txt
  grep -q MORTISE_FRAMING_OK tests/out/fc_framing_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = cruck ]; then
  timeout 1500 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_cruck_test.py" >tests/out/fc_cruck_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_cruck_test.txt
  grep -q MORTISE_CRUCK_OK tests/out/fc_cruck_test.txt || status=1
  if python3 -c "import lxml" 2>/dev/null; then
    python3 tests/validate_btlx.py tests/out/btlx_cruck.btlx | tail -2
    python3 tests/validate_btlx.py tests/out/btlx_cruck.btlx | grep -q BTLX_VALID || status=1
  fi
fi

if [ "$which" = all ] || [ "$which" = japanese ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_japanese_test.py" >tests/out/fc_japanese_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_japanese_test.txt
  grep -q MORTISE_JAPANESE_OK tests/out/fc_japanese_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = modular ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_modular_test.py" >tests/out/fc_modular_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_modular_test.txt
  grep -q MORTISE_MODULAR_OK tests/out/fc_modular_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = wagoya ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_wagoya_test.py" >tests/out/fc_wagoya_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_wagoya_test.txt
  grep -q MORTISE_WAGOYA_OK tests/out/fc_wagoya_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = chinese ]; then
  timeout 1800 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_chinese_test.py" >tests/out/fc_chinese_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_chinese_test.txt
  grep -q MORTISE_CHINESE_OK tests/out/fc_chinese_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = lanna ]; then
  timeout 1800 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_lanna_test.py" >tests/out/fc_lanna_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_lanna_test.txt
  grep -q MORTISE_LANNA_OK tests/out/fc_lanna_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = square_rule ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_square_rule_test.py" >tests/out/fc_square_rule_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_square_rule_test.txt
  grep -q MORTISE_SQUARERULE_OK tests/out/fc_square_rule_test.txt || status=1
fi
if [ "$which" = all ] || [ "$which" = english_barn ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_english_barn_test.py" >tests/out/fc_english_barn_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_english_barn_test.txt
  grep -q MORTISE_BARN_OK tests/out/fc_english_barn_test.txt || status=1
fi
if [ "$which" = all ] || [ "$which" = dutch_barn ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_dutch_barn_test.py" >tests/out/fc_dutch_barn_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_dutch_barn_test.txt
  grep -q MORTISE_DUTCH_OK tests/out/fc_dutch_barn_test.txt || status=1
fi
if [ "$which" = all ] || [ "$which" = reciprocal ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_reciprocal_test.py" >tests/out/fc_reciprocal_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_reciprocal_test.txt
  grep -q MORTISE_RECIPROCAL_OK tests/out/fc_reciprocal_test.txt || status=1
fi
if [ "$which" = all ] || [ "$which" = cape ]; then
  timeout 1500 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_cape_test.py" >tests/out/fc_cape_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_cape_test.txt
  grep -q MORTISE_CAPE_OK tests/out/fc_cape_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = german ]; then
  timeout 1500 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_german_test.py" >tests/out/fc_german_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_german_test.txt
  grep -q MORTISE_GERMAN_OK tests/out/fc_german_test.txt || status=1
  if python3 -c "import lxml" 2>/dev/null; then
    python3 tests/validate_btlx.py tests/out/btlx_german.btlx | tail -2
    python3 tests/validate_btlx.py tests/out/btlx_german.btlx | grep -q BTLX_VALID || status=1
  fi
fi

if [ "$which" = all ] || [ "$which" = cutlist ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_cutlist_test.py" >tests/out/fc_cutlist_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_cutlist_test.txt
  grep -q MORTISE_CUTLIST_OK tests/out/fc_cutlist_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = drawings ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_drawings_test.py" >tests/out/fc_drawings_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_drawings_test.txt
  grep -q MORTISE_DRAWINGS_OK tests/out/fc_drawings_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = btlx ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_btlx_test.py" >tests/out/fc_btlx_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_btlx_test.txt
  grep -q MORTISE_BTLX_OK tests/out/fc_btlx_test.txt || status=1
  # schema validation of the written files on the host (needs lxml)
  if python3 -c "import lxml" 2>/dev/null; then
    python3 tests/validate_btlx.py tests/out/btlx_girt.btlx tests/out/btlx_frame.btlx tests/out/btlx_roof.btlx tests/out/btlx_scarf.btlx \
        | tail -3
    python3 tests/validate_btlx.py tests/out/btlx_girt.btlx tests/out/btlx_frame.btlx tests/out/btlx_roof.btlx tests/out/btlx_scarf.btlx \
        | grep -q BTLX_VALID || status=1
  fi
fi

if [ "$which" = all ] || [ "$which" = legacy ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_legacy_test.py" >tests/out/fc_legacy_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_legacy_test.txt
  grep -q MORTISE_LEGACY_OK tests/out/fc_legacy_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = ifc ]; then
  timeout 900 $CAP flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
      "$PWD/tests/fc_ifc_test.py" >tests/out/fc_ifc_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|== [0-9]+ failed|MORTISE_" tests/out/fc_ifc_test.txt
  grep -q MORTISE_IFC_OK tests/out/fc_ifc_test.txt || status=1
fi

if [ "$which" = all ] || [ "$which" = gui ]; then
  timeout 600 xvfb-run -a -s "-screen 0 1600x1200x24" $CAP flatpak run \
      --socket=x11 --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD \
      "$PWD/tests/fc_gui_test.py" >tests/out/fc_gui_stdout.txt 2>&1
  grep -E "FAIL|EXCEPTION|Traceback|Error|== [0-9]+ failed|MORTISE_" tests/out/fc_gui_test.txt
  grep -q MORTISE_GUI_OK tests/out/fc_gui_test.txt || status=1
  # the GUI run provokes no errors on purpose, so any Python traceback in
  # FreeCAD's own output (task panel callbacks, view providers) is a failure
  if grep -q Traceback tests/out/fc_gui_stdout.txt; then
    echo "Python traceback in tests/out/fc_gui_stdout.txt:"
    grep -A6 Traceback tests/out/fc_gui_stdout.txt | head -20
    status=1
  fi
fi

[ $status = 0 ] && echo "ALL FREECAD TESTS PASSED" || echo "FREECAD TESTS FAILED"
exit $status
