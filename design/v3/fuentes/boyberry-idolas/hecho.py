# Junta las fotos de la función ya hecha en una lámina: python3 juntar.py <carpeta de fotos> <salida>
import sys
from PIL import Image, ImageDraw, ImageFont
d,out=sys.argv[1:3]
F=lambda n,z:ImageFont.truetype(f'/usr/share/fonts/truetype/dejavu/DejaVuSans{n}.ttf',z)
n=[('elegir','1. Eliges a quién le rezas'),('otros','2. El resto de la mesa lo ve'),('bad-si','3. Te contesta a su manera'),('ariana-no','Cuando no te escucha'),('lady-si','Lady Gaga sigue ahí')]
w,h,g,m,top=360,779,24,32,64
W=Image.new('RGB',(5*w+4*g+2*m,h+top+m),'#f6f1e6'); D=ImageDraw.Draw(W)
for i,(x,t) in enumerate(n):
    im=Image.open(f'{d}/hecho-{x}-movil.png').convert('RGB').resize((w,h),Image.LANCZOS)
    W.paste(im,(m+i*(w+g),top)); D.text((m+i*(w+g),24),t,font=F('-Bold',18),fill='#2a2118')
W.save(out,quality=90)
