"""Fotos de perfil para «Reto en 5» (1080x1080; Instagram la recorta en círculo y se ve a ~110 px).
Idea: cuenta en una imagen de qué va la cuenta — una lupa encuentra «el distinto» entre iguales — y el «5».

    python cuenta2/perfil.py   -> cuenta2/perfil_a.png, perfil_b.png, perfil_c.png
"""
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = Path(__file__).resolve().parent.parent
ANTON = str(BASE / "fuentes" / "Anton-Regular.ttf")
EMOJI = str(BASE / "fuentes" / "NotoColorEmoji.ttf")
L = 1080
AMARILLO = (255, 214, 10)


def emoji(e, lado):
    f = ImageFont.truetype(EMOJI, 109)
    img = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((80, 80), e, font=f, embedded_color=True, anchor="mm")
    img = img.crop(img.getbbox())
    k = lado / max(img.size)
    return img.resize((int(img.width * k), int(img.height * k)), Image.LANCZOS)


def degradado(c1, c2, diagonal=True):
    img = Image.new("RGB", (L, L))
    px = img.load()
    for y in range(L):
        for x in range(0, L, 1):
            k = ((x + y) / (2 * L)) if diagonal else y / L
            px[x, y] = tuple(int(a + (b - a) * k) for a, b in zip(c1, c2))
    return img.convert("RGBA")


def sombra(img, capa, desp=(0, 18), radio=22, alfa=150):
    s = Image.new("RGBA", img.size, (0, 0, 0, 0))
    a = capa.getchannel("A").point(lambda v: int(v * alfa / 255))
    s.putalpha(a)
    s = s.filter(ImageFilter.GaussianBlur(radio))
    img.alpha_composite(s, desp)
    img.alpha_composite(capa)


def lupa(cx, cy, r, grosor=46, angulo=math.radians(45), mango=300):
    """Lupa blanca con borde negro grueso (se lee bien en pequeño)."""
    capa = Image.new("RGBA", (L, L), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    hx, hy = cx + (r + grosor * 0.4) * math.cos(angulo), cy + (r + grosor * 0.4) * math.sin(angulo)
    ex, ey = hx + mango * math.cos(angulo), hy + mango * math.sin(angulo)
    d.line([hx, hy, ex, ey], fill="black", width=110)
    d.line([hx, hy, ex, ey], fill=(40, 40, 50), width=82)
    d.ellipse([ex - 55, ey - 55, ex + 55, ey + 55], fill="black")
    d.ellipse([ex - 41, ey - 41, ex + 41, ey + 41], fill=(40, 40, 50))
    d.ellipse([cx - r - grosor - 12, cy - r - grosor - 12, cx + r + grosor + 12, cy + r + grosor + 12], fill="black")
    d.ellipse([cx - r - grosor, cy - r - grosor, cx + r + grosor, cy + r + grosor], fill="white")
    d.ellipse([cx - r - 12, cy - r - 12, cx + r + 12, cy + r + 12], fill="black")
    return capa


def lente(img, cx, cy, r, contenido):
    """Pega `contenido` (RGBA del tamaño del lienzo) recortado al círculo de la lente."""
    m = Image.new("L", (L, L), 0)
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    vacio = Image.new("RGBA", (L, L), (0, 0, 0, 0))
    img.alpha_composite(Image.composite(contenido, vacio, m))
    brillo = Image.new("RGBA", (L, L), (0, 0, 0, 0))
    ImageDraw.Draw(brillo).ellipse([cx - r * 0.75, cy - r * 0.8, cx - r * 0.05, cy - r * 0.35], fill=(255, 255, 255, 70))
    img.alpha_composite(Image.composite(brillo.filter(ImageFilter.GaussianBlur(10)), vacio, m))


def cinco(d, x, y, tam, borde=20):
    d.text((x, y), "5", font=ImageFont.truetype(ANTON, tam), fill=AMARILLO, anchor="mm",
           stroke_width=borde, stroke_fill="black")


def variante_a(destino):
    """Lupa grande sobre un mosaico de 😀; dentro de la lente, el 😃 distinto. «5» en una chapa."""
    img = degradado((88, 24, 168), (255, 64, 129))
    base = emoji("😀", 110)
    rnd = random.Random(2)
    mosaico = Image.new("RGBA", (L, L), (0, 0, 0, 0))
    for fy in range(-1, 10):
        for fx in range(-1, 10):
            x, y = fx * 135 + (60 if fy % 2 else 0), fy * 135
            s = base.rotate(rnd.uniform(-12, 12), expand=True)
            mosaico.alpha_composite(s, (x, y))
    mosaico.putalpha(mosaico.getchannel("A").point(lambda v: int(v * 0.35)))
    img.alpha_composite(mosaico)
    cx, cy, r = 470, 450, 255
    sombra(img, lupa(cx, cy, r))
    dentro = Image.new("RGBA", (L, L), (255, 255, 255, 255))
    grande = emoji("😃", 330)
    dentro.alpha_composite(grande, (cx - grande.width // 2, cy - grande.height // 2))
    lente(img, cx, cy, r, dentro)
    chapa = Image.new("RGBA", (L, L), (0, 0, 0, 0))
    d = ImageDraw.Draw(chapa)
    d.ellipse([650, 610, 930, 890], fill="black")
    d.ellipse([664, 624, 916, 876], fill=(235, 59, 90))
    cinco(d, 790, 742, 250, 14)
    sombra(img, chapa, (0, 10), 14, 120)
    img.convert("RGB").save(destino)


def variante_b(destino):
    """Solo lupa con un «5» enorme dentro: lo más legible en miniatura."""
    img = degradado((40, 20, 150), (255, 64, 129))
    cx, cy, r = 470, 455, 280
    sombra(img, lupa(cx, cy, r, mango=280))
    dentro = Image.new("RGBA", (L, L), (0, 0, 0, 0))
    ImageDraw.Draw(dentro).ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 245, 210))
    cinco(ImageDraw.Draw(dentro), cx, cy + 10, 470, 22)
    lente(img, cx, cy, r, dentro)
    img.convert("RGB").save(destino)


def variante_c(destino):
    """Cuadrícula 3x3 de ⭐ con una 🌟 rodeada por un aro amarillo y el «5» abajo: enseña el juego."""
    img = degradado((88, 24, 168), (255, 120, 40))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([170, 150, 910, 760], 60, fill="white", outline="black", width=14)
    base, dist = emoji("⭐", 150), emoji("🌟", 150)
    for f in range(3):
        for c in range(4):
            s = dist if (c, f) == (2, 1) else base
            x, y = 245 + c * 165, 245 + f * 180
            img.alpha_composite(s, (x - s.width // 2, y - s.height // 2))
    d = ImageDraw.Draw(img)
    d.ellipse([245 + 2 * 165 - 100, 245 + 180 - 100, 245 + 2 * 165 + 100, 245 + 180 + 100], outline=AMARILLO, width=18)
    d.ellipse([245 + 2 * 165 - 110, 245 + 180 - 110, 245 + 2 * 165 + 110, 245 + 180 + 110], outline="black", width=6)
    cinco(d, 540, 865, 260, 16)
    img.convert("RGB").save(destino)


if __name__ == "__main__":
    out = BASE / "cuenta2"
    variante_a(out / "perfil_a.png")
    variante_b(out / "perfil_b.png")
    variante_c(out / "perfil_c.png")
    # vista previa: cada una recortada en círculo, grande y en miniatura (como se ve en Instagram)
    prev = Image.new("RGB", (3 * 380 + 40, 520), (250, 250, 250))
    m = Image.new("L", (360, 360), 0)
    ImageDraw.Draw(m).ellipse([0, 0, 359, 359], fill=255)
    for i, n in enumerate("abc"):
        im = Image.open(out / f"perfil_{n}.png").resize((360, 360), Image.LANCZOS)
        prev.paste(im, (20 + i * 380, 20), m)
        mini = im.resize((110, 110), Image.LANCZOS)
        prev.paste(mini, (145 + i * 380, 395), m.resize((110, 110)))
    prev.save(out / "perfil_vista.png")
