#!/usr/bin/env bash
# Regenera toda la biblioteca. Requiere Python 3.13 y: pip install bpy numpy pillow
set -euo pipefail
cd "$(dirname "$0")/blender_scripts"; PY=${PYTHON:-python3}
$PY define_roster.py
$PY build_character.py
$PY export_animations.py
$PY build_crowd.py
(cd ../.. && npx tsx scripts/export-tracks.mts); $PY motion_match.py
$PY build_stadium_campnou.py
$PY build_props.py
$PY ../audio/build_audio.py
$PY build_manifest.py
