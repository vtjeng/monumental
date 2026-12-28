#!/bin/sh
# Run from the checkout with a baseline commit. Serve the temporary copy
# locally only. Both versions receive the same 80 camera positions per size.
set -eu
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
dir="$tmp/bench"
mkdir -p "$dir/baseline"
# Benchmark the published reader and gazetteer, including generated files.
node tools/stage.mjs
cp -R public/india/. "$dir/"
revision=${1:-HEAD^}
# The old benchmark baseline can predate the split into two source trees.
if git cat-file -e "$revision:india/index.html" 2>/dev/null; then
 mkdir "$tmp/source"
 git archive "$revision" | tar -x -C "$tmp/source"
 (cd "$tmp/source" && node tools/stage.mjs)
 cp -R "$tmp/source/public/india/." "$dir/baseline/"
else
 git archive "$revision" dist | tar -x --strip-components=1 -C "$dir/baseline"
fi
for path in "$dir" "$dir/baseline";do
 cat tests/positions.js tests/clutter.js >"$path/positions.js"
 sed 's#<script defer src="atlas.js"></script>#&<script defer src="positions.js"></script>#' "$path/index.html" >"$path/measure.html"
done
cp tests/bench.js tests/bench.html tests/perf.* "$dir/"
echo 'Open /bench.html for fixed positions, /bench.html?clutter for edge density, or /perf.html for scrolling.'
python3 -m http.server --bind 127.0.0.1 --directory "$dir" 8020
