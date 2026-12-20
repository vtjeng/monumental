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
inkscape monumental.svg -w 1210 -o "$tmp/title.png" 2>/dev/null
convert -size 2400x1260 xc:'#fbf9f2' -fill none -stroke '#18242b' -strokewidth 4 -draw 'rectangle 38,38 2362,1222' \
 -strokewidth 1.7 -draw 'rectangle 49,49 2351,1211' \
 -stroke none -gravity north "$tmp/title.png" -geometry +0+127 -composite \
 \( -background transparent -fill '#82262a' -font ../shared/fonts/Source-Semibold.woff2 -pointsize 54 -kerning 1.4 label:'Fifty monuments from before 1500' \) -gravity north -geometry +0+247 -composite \
 \( plates/242.jpg -resize 1164x -level 5%,96% \) -gravity north -geometry +0+331 -compose multiply -composite \
 \( -background transparent -fill '#27353b' -font ../shared/fonts/Source-Italic.woff2 -pointsize 43 label:'Adinatha Temple, Ranakpur' \) -gravity north -geometry +0+1110 -compose over -composite \
 -resize 1200x630 -depth 8 -strip PNG24:social-card.png
