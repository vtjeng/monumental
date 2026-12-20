"""Cut the engraved masthead from the atlas's local Source Serif face."""
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from pathlib import Path
f=TTFont('shared/fonts/burg.woff2')
gs=f.getGlyphSet()
p=SVGPathPen(gs,ntos=lambda x:str(round(x,2)))
x=0
for ch in 'MONUMENTAL INDIA':
    g=gs[f.getBestCmap()[ord(ch)]]
    g.draw(TransformPen(p,(.131,0,0,-.128,x,94)))
    x+=g.width*.131+5
original=Path('india/lettering.svg').read_text()
Path('india/monumental.svg').write_text(original.split('viewBox=')[0]+f'viewBox="-4 0 {round(x+6)} 104">\n<defs><path id="title" d="{p.getCommands()}"/>\n<pattern'+original.split('<pattern')[1])
print(round(x+6))
