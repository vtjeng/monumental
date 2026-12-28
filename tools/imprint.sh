#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../india"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for size in 16 32 180; do
 inkscape seal.svg -w "$size" -o "$tmp/$size.png" 2>/dev/null
done
cp "$tmp/32.png" favicon.png
convert "$tmp/180.png" -background '#82262a' -alpha remove -alpha off -strip apple-touch-icon.png
convert "$tmp/16.png" favicon.png favicon.ico
