cd "$(git rev-parse --show-toplevel)"; F=design/v3/fuentes/lamina-capturas.mjs
node design/v3/fuentes/buzon-github/cap.mjs http://localhost:5198 ${SESION:?sesión guardada} ${OUT:?carpeta de las capturas} || exit 1
python3 - <<P
from PIL import Image
a,c=[Image.open('${OUT:?carpeta de las capturas}/%s.png'%n).convert('RGB') for n in ('aviso','caja')]
c=c.resize((780,int(c.height*780/c.width))); o=Image.new('RGB',(780,a.height+c.height+60),'#f6eedb'); o.paste(a,(0,0)); o.paste(c,(0,a.height+60)); o.save('${OUT:?carpeta de las capturas}/col3.png')
P
node $F ${OUT:?carpeta de las capturas}/l1.png "El buzón: acuse, estados y aviso" "390:1. Recién enviado, según lo que cuentes:${OUT:?carpeta de las capturas}/recibido.png" "390:2. Cómo va cada mensaje:${OUT:?carpeta de las capturas}/estados.png" "390:3. El aviso, y la caja con su nota nueva:${OUT:?carpeta de las capturas}/col3.png"
node $F ${OUT:?carpeta de las capturas}/l2.png "En el ordenador" "1226:Lo que ve quien escribe:${OUT:?carpeta de las capturas}/pc.png"
node $F ${OUT:?carpeta de las capturas}/l3.png "En Administración" "1226:El primero, con el borrador hecho. El segundo, a punto de revisarse:${OUT:?carpeta de las capturas}/admin.png"
python3 - <<P
from PIL import Image
ims=[Image.open('${OUT:?carpeta de las capturas}/l%d.png'%i).convert('RGB') for i in (1,2,3)]
w=max(i.width for i in ims); h=sum(i.height for i in ims); o=Image.new('RGB',(w,h),'#f6eedb'); y=0
for i in ims: o.paste(i,(0,y)); y+=i.height
o=o.resize((1500,int(h*1500/w))); o.save('${OUT:?carpeta de las capturas}/buzon-2.jpg',quality=86); o.save('design/v3/buzon-2-estados-y-borradores.webp',quality=80)
o.crop((0,0,1500,1700)).save('${OUT:?carpeta de las capturas}/see.jpg')
P
