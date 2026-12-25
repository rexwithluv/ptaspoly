import json
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
f=TTFont('NimbusSansNarrow-Bold.otf');gs=f.getGlyphSet();cm=f.getBestCmap()
def word(t,sx):
    P=SVGPathPen(gs,ntos=lambda v:str(round(v,1)));B=BoundsPen(gs);x=0
    for ch in t:
        g=gs[cm[ord(ch)]]
        for pen in (P,B): g.draw(TransformPen(pen,(sx,0,0,-1,x*sx,0)))
        x+=g.width
    return P.getCommands(),B.bounds
d,b=word('boyberry',.753);print(b,(b[2]-b[0])/(b[3]-b[1]))
json.dump(dict(d=d,b=b),open('word.json','w'))
