#!/bin/sh
# Run from the checkout with a baseline commit. Serve the temporary copy
# locally only. Both versions receive the same 80 camera positions per size.
set -eu
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
cp -R shared/. india/. "$dir/"
mkdir "$dir/baseline"
revision=${1:-HEAD^}
# The old benchmark baseline can predate the split into two source trees.
if git cat-file -e "$revision:india/index.html" 2>/dev/null; then
 set -- india shared
else
 set -- dist
fi
git archive "$revision" "$@" | tar -x --strip-components=1 -C "$dir/baseline"
for path in "$dir" "$dir/baseline";do
 cat tests/positions.js tests/clutter.js >"$path/positions.js"
 sed 's#<script defer src="atlas.js"></script>#&<script defer src="positions.js"></script>#' "$path/index.html" >"$path/measure.html"
done
cp tests/bench.js tests/bench.html tests/perf.* "$dir/"
echo 'Open /bench.html for fixed positions, /bench.html?clutter for edge density, or /perf.html for scrolling.'
python3 -m http.server --bind 127.0.0.1 --directory "$dir" 8020
