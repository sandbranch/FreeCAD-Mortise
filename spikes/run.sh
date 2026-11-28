#!/bin/sh
# Run one spike script in headless FreeCAD (flatpak), memory-capped.
# Usage: spikes/run.sh spikes/spike_x.py
# FreeCADCmd exits 0 even on uncaught exceptions: scripts print a
# SPIKE-OK marker on success, so grep the output for it.
script="$(readlink -f "$1")"
exec systemd-run --user --scope -q -p MemoryMax=2G -p MemorySwapMax=0 \
  flatpak run --command=FreeCADCmd org.freecad.FreeCAD "$script" 2>&1
