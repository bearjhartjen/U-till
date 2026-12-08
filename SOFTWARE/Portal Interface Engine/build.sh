#!/bin/sh
# Build a PIE sketch without renaming anything.
#
# arduino-cli wants the sketch's main file to match its folder name, and the
# folder under SOFTWARE/ is "Portal Interface Engine" while sketches are named
# like V1.9.ino. Copy the sketch into a correctly named temp folder and build
# there, so nothing in the repo is moved or rewritten.
#
#   ./build.sh [sketch.ino]     # default: the single .ino next to this script
#   FQBN=... ./build.sh        # override the board
#   BUILD_DIR=... ./build.sh   # keep the build output

set -e
here=$(dirname "$(readlink -f "$0")")
fqbn=${FQBN:-rp2040:rp2040:rpipico2}
out=${BUILD_DIR:-}

if [ "$#" -gt 0 ]; then
    sketch=$1
else
    set -- "$here"/*.ino
    if [ "$#" -ne 1 ] || [ ! -f "$1" ]; then
        echo "build.sh: put exactly one .ino next to this script, or pass one explicitly." >&2
        exit 1
    fi
    sketch=$1
fi
if [ ! -f "$sketch" ]; then
    echo "build.sh: sketch not found: $sketch" >&2
    exit 1
fi

name=$(basename "$sketch" .ino)
tmp=$(mktemp -d "${TMPDIR:-/tmp}/pie-build.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/$name"
cp "$sketch" "$tmp/$name/$name.ino"
if [ -n "$out" ]; then
    arduino-cli compile --fqbn "$fqbn" --build-path "$out" "$tmp/$name"
else
    arduino-cli compile --fqbn "$fqbn" "$tmp/$name"
fi
