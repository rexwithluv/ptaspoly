# Junta las fotos del recorrido: python3 recorrido.py <carpeta de fotos> <salida>
import sys
from PIL import Image, ImageDraw, ImageFont
d, out = sys.argv[1:3]
font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 19)
T = ['1. Eliges a quién le rezas', '2. Te confiesas (3 preguntas)', '3. Rezas', '4. Esperas', '5. Lo que ve el resto', '6. Te escucha', '7. No te escucha', '8. Solo quedáis dos', '9. En el historial']
w, h, g, m, t, cols = 340, 736, 24, 30, 46, 5
W = Image.new('RGB', (cols * w + (cols - 1) * g + 2 * m, 2 * (h + t) + g + 2 * m), '#f6f1e6')
D = ImageDraw.Draw(W)
for i, name in enumerate(T):
    x, y = m + i % cols * (w + g), m + i // cols * (h + t + g)
    D.text((x, y), name, font=font, fill='#2a2118')
    W.paste(Image.open(f'{d}/rec-{i + 1}.png').convert('RGB').resize((w, h), Image.LANCZOS), (x, y + t))
W.save(out, quality=90)
