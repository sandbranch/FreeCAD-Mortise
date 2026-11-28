# The fc_*.py scripts run inside FreeCAD (tests/run_freecad_tests.sh), not
# under pytest; importing them here would also overwrite their logs.
collect_ignore_glob = ["fc_*.py"]
