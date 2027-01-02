# lámina «El BoyBerry con tu tema»: junta las capturas de e2e/layout.mjs (LAYOUT_THEMES=1 LAYOUT_SHOTS=1)
import sys
from PIL import Image, ImageDraw, ImageFont
new, old, out = sys.argv[1:4]
F = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', n)
T = [('tradicional', 'Tradicional'), ('casina', 'Casiña'), ('burbuja', 'Burbuja'), ('rua', 'Rúa')]
W = 1640; o = Image.new('RGB', (W, 2330), '#f6eedb'); d = ImageDraw.Draw(o)
def text(x, y, s, n=22): d.text((x, y), s, font=F(n), fill='#1f1a14')
pc = lambda p: Image.open(p).convert('RGB').crop((70, 0, 1210, 620)).resize((790, 430), 3)
text(20, 16, 'El BoyBerry con tu tema', 32)
text(20, 74, 'Antes (v3.1.0): igual para todo el mundo')
o.paste(pc(f'{old}/look-boyberry-partida-desktop-1280.png'), (20, 110))
text(840, 110, 'Ahora: los colores son los del BoyBerry;', 20); text(840, 140, 'las esquinas, los bordes, las sombras,', 20); text(840, 170, 'los botones y la letra, los de tu tema.', 20)
for i, (k, name) in enumerate(T):
    x, y = 20 + i % 2 * 810, 570 + i // 2 * 490
    text(x, y, name); o.paste(pc(f'{new}/theme-boyberry-partida-desktop-1280-{k}-dark.png'), (x, y + 36))
    m = Image.open(f'{new}/theme-boyberry-calle-phone-375-{k}-dark.png').convert('RGB'); m = m.resize((388, m.height * 388 // m.width), 3)
    text(20 + i * 404, 1560, name, 20); o.paste(m.crop((0, 0, 388, 720)), (20 + i * 404, 1592))
o.save(out, quality=86)
