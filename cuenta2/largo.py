"""Vídeo largo de YouTube para «Reto en 5» (1920x1080), sin voz: texto + música.
Estilo de los más vistos del género (QUIZZER HORA, GENIAL…): colores vivos, banner arriba con lo que hay que
buscar, cuadrícula a todo lo ancho, 4 dificultades, mascota en la esquina, barra de tiempo y pantalla final.
  Parte 1: encuentra el diferente (fácil, medio, difícil, experto).
  Parte 2: busca las 3 diferencias entre dos imágenes.
Música: reggaeton de la Biblioteca de audio de YouTube, sin atribución (herramientas/musica/LICENCIAS.txt).

    python cuenta2/largo.py --muestra     -> cuenta2/largos/muestra.mp4 + miniatura
    python cuenta2/largo.py 1             -> cuenta2/largos/largo_01.mp4 (~12 min) + miniatura + textos
"""
import math
import random
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

import retos
from retos import AMARILLO, TASA, fuente, sprite
import reels

W, H, FPS = 1920, 1080, 30
SALIDA = retos.BASE / "cuenta2" / "largos"
CANAL = "RETO EN 5"
MASCOTA = "🦉"
BLANCO, OSCURO = (255, 255, 255), (30, 30, 50)
MUSICA = retos.BASE / "herramientas" / "musica"
# ---------- edición Navidad: (base, distinto, giro, qué buscar, qué era) ----------
# distinto: «tonoN:X» = el mismo emoji con el color girado N grados; «flip:X» = dado la vuelta;
#           «peq:X» = un poco más pequeño; «rot:X» = un poco girado
# Fácil ya no es «un objeto cualquiera»: son parecidos; cada dificultad esconde el cambio un poco más.
FACIL = [("🎄", "🌲", 8, "EL ÁRBOL", "¡ERA UN PINO!"), ("⛄", "☃️", 8, "EL MUÑECO", "¡ERA OTRO MUÑECO!"),
         ("🎅", "🤶", 8, "EL PAPÁ NOEL", "¡ERA MAMÁ NOEL!"), ("🔔", "🛎️", 8, "LA CAMPANA", "¡ERA UN TIMBRE!"),
         ("⭐", "🌟", 8, "LA ESTRELLA", "¡ESA BRILLABA!"), ("🎁", "📦", 8, "EL REGALO", "¡ERA UNA CAJA!"),
         ("🦌", "🐐", 8, "EL RENO", "¡ERA UNA CABRA!"), ("🕯️", "🪔", 8, "LA VELA", "¡ERA UNA LÁMPARA!"),
         ("🧣", "🧤", 8, "LA BUFANDA", "¡ERA UN GUANTE!"), ("🍪", "🥠", 8, "LA GALLETA", "¡ERA DE LA SUERTE!")]
MEDIO = [(e, "tono20:" + e, 8, n, "¡ERA DE OTRO COLOR!") for e, n in
         [("🎁", "EL REGALO"), ("🧦", "EL CALCETÍN"), ("🎄", "EL ÁRBOL"), ("🧣", "LA BUFANDA"),
          ("🍭", "LA PIRULETA"), ("🔔", "LA CAMPANA"), ("🎀", "EL LAZO"), ("🎈", "EL GLOBO"),
          ("🍬", "EL CARAMELO"), ("🧤", "EL GUANTE")]]
DIFICIL = [(e, "flip:" + e, 14, n, "¡ESTABA AL REVÉS!") for e, n in
           [("🧦", "EL CALCETÍN"), ("🦌", "EL RENO"), ("🧤", "EL GUANTE"), ("🍭", "LA PIRULETA"),
            ("🍬", "EL CARAMELO"), ("🛷", "EL TRINEO"), ("🎺", "LA TROMPETA"), ("🐧", "EL PINGÜINO"),
            ("⛸️", "EL PATÍN"), ("🐕", "EL PERRO")]]
EXPERTO = [("🎄", "peq:🎄", 0, "EL ÁRBOL", "¡ERA MÁS PEQUEÑO!"), ("🎁", "tono12:🎁", 0, "EL REGALO", "¡ERA DE OTRO COLOR!"),
           ("🍭", "rot:🍭", 0, "LA PIRULETA", "¡ESTABA GIRADA!"), ("🔔", "peq:🔔", 0, "LA CAMPANA", "¡ERA MÁS PEQUEÑA!"),
           ("🧦", "tono12:🧦", 0, "EL CALCETÍN", "¡ERA DE OTRO COLOR!"), ("🎅", "flip:🎅", 0, "EL PAPÁ NOEL",
                                                                         "¡ESTABA AL REVÉS!"),
           ("🦌", "rot:🦌", 0, "EL RENO", "¡ESTABA TORCIDO!"), ("⭐", "peq:⭐", 0, "LA ESTRELLA", "¡ERA MÁS PEQUEÑA!"),
           ("🧣", "tono12:🧣", 0, "LA BUFANDA", "¡ERA DE OTRO COLOR!"), ("🍪", "flip:🍪", 0, "LA GALLETA",
                                                                       "¡ESTABA AL REVÉS!")]
# (nombre, color, segundos, columnas, filas, estrellas, parejas): menos tiempo y más emojis que antes
FASES = [("FÁCIL", (40, 170, 90), 5, 12, 6, 1, FACIL),
         ("MEDIO", (30, 120, 220), 6, 14, 7, 2, MEDIO),
         ("DIFÍCIL", (225, 60, 60), 8, 16, 8, 3, DIFICIL),
         ("EXPERTO", (125, 60, 205), 10, 18, 9, 4, EXPERTO)]
SEG_DIF, REVELA_DIF = 20, 3.2
CARTA, REVELA = 1.0, 2.0
PANEL = (60, 185, 1860, 1000)          # caja blanca de la cuadrícula
BAR_Y = 1040
ROJO = (200, 35, 55)
VERDE = (30, 140, 70)
COLOR_P2 = (200, 40, 70)


def tono(img, grados):
    r, g, b, a = img.split()
    h, s, v = Image.merge("RGB", (r, g, b)).convert("HSV").split()
    h = h.point(lambda x: (x + int(grados / 360 * 255)) % 256)
    out = Image.merge("HSV", (h, s, v)).convert("RGB").convert("RGBA")
    out.putalpha(a)
    return out


def variante(spec, lado):
    efecto, _, e = spec.rpartition(":")
    if efecto.startswith("tono"):
        return tono(sprite(e, lado), int(efecto[4:]))
    if efecto == "flip":
        return ImageOps.mirror(sprite(e, lado))
    if efecto == "peq":
        return sprite(e, int(lado * 0.84))
    if efecto == "rot":
        return sprite(e, lado).rotate(-20, resample=Image.BICUBIC, expand=True)
    return sprite(e, lado)


# ---------- dibujo ----------
_fondos = {}


def fondo(color):
    """Color vivo con un estampado suave de copos y estrellas (como los canales grandes del género)."""
    if color not in _fondos:
        g = Image.new("RGBA", (W, H), (*color, 255))
        d = ImageDraw.Draw(g)
        claro = tuple(min(255, c + 40) for c in color)
        for y in range(H):
            k = y / H
            d.line([(0, y), (W, y)], fill=tuple(int(claro[i] * (1 - k) + color[i] * 0.8 * k) for i in range(3)))
        motivo = []
        for e in ("❄️", "⭐"):
            blanco = Image.new("RGBA", sprite(e, 70).size, (255, 255, 255, 0))
            blanco.putalpha(sprite(e, 70).getchannel("A").point(lambda v: int(v * 0.13)))
            motivo.append(blanco)
        for fila, y in enumerate(range(-20, H, 150)):
            for col, x in enumerate(range(-40 + (fila % 2) * 90, W, 180)):
                g.alpha_composite(motivo[(fila + col) % 2], (x, y))
        _fondos[color] = g
    return _fondos[color].copy()


def texto(d, xy, s, tam, color=BLANCO, borde=0, ancla="mm", sombra=True):
    f = fuente(tam)
    if sombra:
        d.text((xy[0] + 3, xy[1] + 5), s, font=f, fill=(0, 0, 0, 90), anchor=ancla)
    d.text(xy, s, font=f, fill=color, anchor=ancla, stroke_width=borde, stroke_fill=(0, 0, 0))


def frase(d, cx, cy, partes, ancho, tam):
    """Texto en varios colores en una línea, centrado y ajustado al ancho."""
    while tam > 30 and sum(d.textlength(s, font=fuente(tam)) for s, _ in partes) > ancho:
        tam -= 2
    f = fuente(tam)
    x = cx - sum(d.textlength(s, font=f) for s, _ in partes) / 2
    for s, col in partes:
        d.text((x, cy), s, font=f, fill=col, anchor="lm")
        x += d.textlength(s, font=f)


def estrella(d, cx, cy, r, color):
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        rr = r if k % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=color)


def estrellas(d, cx, cy, r, n, total=4):
    for k in range(total):
        estrella(d, cx + (k - (total - 1) / 2) * r * 2.3, cy, r, AMARILLO if k < n else (255, 255, 255, 90))


def pastilla(d, cx, cy, s, tam, color, alfa=255, texto_col=BLANCO):
    f = fuente(tam)
    w = d.textlength(s, font=f)
    d.rounded_rectangle([cx - w / 2 - 34, cy - tam * 0.72, cx + w / 2 + 34, cy + tam * 0.72], int(tam * 0.72),
                        fill=(*color, alfa))
    d.text((cx, cy), s, font=f, fill=(*texto_col[:3], alfa), anchor="mm")


def suave(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def rebote(x):
    x = max(0.0, min(1.0, x))
    return 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2


_masc = {}


def mascota(img, cx, cy, r, anillo=AMARILLO):
    """La mascota del canal: el búho «vista de águila» en una chapa redonda."""
    if r not in _masc:
        m = Image.new("RGBA", (2 * r + 20, 2 * r + 20), (0, 0, 0, 0))
        d = ImageDraw.Draw(m)
        d.ellipse([10, 16, 10 + 2 * r, 16 + 2 * r], fill=(0, 0, 0, 70))
        d.ellipse([10, 10, 10 + 2 * r, 10 + 2 * r], fill=(255, 255, 255), outline=anillo, width=max(4, r // 9))
        s = sprite(MASCOTA, int(r * 1.3))
        m.alpha_composite(s, (10 + r - s.width // 2, 10 + r - s.height // 2))
        _masc[r] = m
    m = _masc[r]
    img.alpha_composite(m, (int(cx - m.width / 2), int(cy - m.height / 2)))


def cabecera(img, d, fase, n, partes_txt, color_badge):
    """Insignia del nivel a la izquierda, banner con lo que hay que buscar y mascota a la derecha."""
    d.rounded_rectangle([40, 35, 215, 150], 26, fill=(*color_badge, 255), outline=BLANCO, width=5)
    if fase is not None:
        texto(d, (127, 80), str(n), 62, sombra=False)
        estrellas(d, 127, 127, 11, FASES[fase][5])
    else:
        texto(d, (127, 92), f"{n}", 70, sombra=False)
    d.rounded_rectangle([245, 42, 1675, 145], 50, fill=(255, 255, 255, 250))
    frase(d, 960, 93, partes_txt, 1340, 66)
    mascota(img, 1782, 92, 58)


def barra(d, quedan, seg):
    x0, x1 = PANEL[0], PANEL[2]
    d.rounded_rectangle([x0, BAR_Y - 13, x1, BAR_Y + 13], 13, fill=(255, 255, 255, 70))
    k = max(0.0, quedan / seg)
    col = (60, 210, 110) if k > 0.5 else AMARILLO if k > 0.2 else (255, 70, 70)
    d.rounded_rectangle([x0, BAR_Y - 13, x0 + max(26, (x1 - x0) * k), BAR_Y + 13], 13, fill=col)


_panel = None


def panel_blanco():
    global _panel
    if _panel is None:
        s = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        x0, y0, x1, y1 = PANEL
        ImageDraw.Draw(s).rounded_rectangle([x0, y0 + 12, x1, y1 + 12], 40, fill=(0, 0, 0, 90))
        s = s.filter(ImageFilter.GaussianBlur(14))
        ImageDraw.Draw(s).rounded_rectangle(PANEL, 40, fill=(255, 255, 255, 255))
        _panel = s
    return _panel


class Rejilla:
    def __init__(self, pareja, cols, filas, semilla):
        base, distinto, giro, self.nombre, self.era = pareja
        self.cols, self.filas = cols, filas
        aw, ah = PANEL[2] - PANEL[0] - 60, PANEL[3] - PANEL[1] - 50
        self.celda = min(aw // cols, ah // filas)
        self.x0 = PANEL[0] + (PANEL[2] - PANEL[0] - self.celda * cols) // 2
        self.y0 = PANEL[1] + (PANEL[3] - PANEL[1] - self.celda * filas) // 2
        rnd = random.Random(semilla)
        self.pos = (rnd.randrange(1, cols - 1), rnd.randrange(0, filas))
        lado = int(self.celda * 0.84)
        b, self.dist = sprite(base, lado), variante(distinto, lado)
        self.capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.tenue = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        bt = b.copy()
        bt.putalpha(bt.getchannel("A").point(lambda v: int(v * 0.18)))
        for c in range(cols):
            for f in range(filas):
                cx, cy = self.centro(c, f)
                s = self.dist if (c, f) == self.pos else b
                g = rnd.uniform(-giro, giro)
                if g:
                    s = s.rotate(g, resample=Image.BICUBIC, expand=True)
                self.capa.alpha_composite(s, (cx - s.width // 2, cy - s.height // 2))
                if (c, f) != self.pos:
                    self.tenue.alpha_composite(bt, (cx - bt.width // 2, cy - bt.height // 2))
        self.panel = panel_blanco()
        self.completa = Image.alpha_composite(self.panel, self.capa)
        self.revelada = Image.alpha_composite(self.panel, self.tenue)

    def centro(self, c, f):
        return self.x0 + c * self.celda + self.celda // 2, self.y0 + f * self.celda + self.celda // 2

    def entrada(self, img, ts):
        """La cuadrícula aparece fila a fila, rápido."""
        if ts >= 0.45:
            img.alpha_composite(self.completa)
            return
        img.alpha_composite(self.panel)
        for f in range(self.filas):
            e = suave((ts - f * 0.2 / self.filas) / 0.2)
            if e <= 0:
                continue
            y0 = self.y0 + f * self.celda
            tira = self.capa.crop((0, y0 - 12, W, y0 + self.celda + 12))
            if e < 1:
                tira.putalpha(tira.getchannel("A").point(lambda v, e=e: int(v * e)))
            img.alpha_composite(tira, (0, y0 - 12 + int(16 * (1 - e))))


# ---------- busca las diferencias (escenas de Navidad) ----------
ESCENAS = [("NOCHE DE NAVIDAD", (15, 25, 75), (60, 85, 165), (236, 242, 252), ["🌙", "⭐", "🌟", "🛷", "❄️"],
            ["🎄", "⛄", "🎁", "🦌", "🎅", "🧦", "🍪", "🔔", "🕯️", "🐧", "🧣", "🏠", "🌲", "🍬"]),
           ("TALLER DE PAPÁ NOEL", (175, 55, 60), (215, 100, 90), (150, 95, 60), ["⭐", "🔔", "🎀", "🎈", "🕯️"],
            ["🎁", "🧸", "🚂", "🪀", "🎅", "🤶", "🍪", "🥛", "🧦", "🪁", "🎨", "🎄", "🍭", "📦"]),
           ("PUEBLO NEVADO", (110, 165, 230), (200, 225, 250), (238, 244, 255), ["☁️", "🐦", "⭐", "❄️", "🎈"],
            ["🏠", "🏡", "⛪", "🌲", "⛄", "🦌", "🛷", "🧤", "🐕", "🎄", "🏘️", "🦊", "🐈", "⛸️"])]
NO_COLOR = {"⛄", "☁️", "❄️", "🥛", "🌙"}       # casi blancos: cambiarles el color no se notaría

# ---------- edición 2: Especial Nochebuena (todo distinto de la 1, y la última fase es «IMPOSIBLE») ----------
FACIL2 = [("🐻", "🧸", 8, "EL OSO", "¡ERA UN PELUCHE!"), ("🧁", "🍰", 8, "LA MAGDALENA", "¡ERA UN PASTEL!"),
          ("🎆", "🎇", 8, "EL FUEGO ARTIFICIAL", "¡ERA UNA BENGALA!"), ("🍊", "🍑", 8, "LA MANDARINA",
                                                                       "¡ERA UN MELOCOTÓN!"),
          ("🎉", "🎊", 8, "EL PETARDO", "¡ERA CONFETI!"), ("🍩", "🥯", 8, "EL DÓNUT", "¡ERA UN BAGEL!"),
          ("🦊", "🐺", 8, "EL ZORRO", "¡ERA UN LOBO!"), ("🕰️", "⏰", 8, "EL RELOJ", "¡ERA UN DESPERTADOR!"),
          ("🍇", "🫐", 8, "EL RACIMO", "¡ERAN ARÁNDANOS!"), ("👼", "🧚", 8, "EL ANGELITO", "¡ERA UN HADA!")]
MEDIO2 = [(e, "tono20:" + e, 8, n, "¡ERA DE OTRO COLOR!") for e, n in
          [("🧸", "EL OSITO"), ("🍓", "LA FRESA"), ("🧁", "LA MAGDALENA"), ("👑", "LA CORONA"),
           ("🎂", "LA TARTA"), ("🍇", "EL RACIMO"), ("🍩", "EL DÓNUT"), ("🪅", "LA PIÑATA"),
           ("🛍️", "LA BOLSA"), ("🎊", "EL CONFETI")]]
DIFICIL2 = [(e, "flip:" + e, 14, n, "¡ESTABA AL REVÉS!") for e, n in
            [("🐈", "EL GATO"), ("🚂", "EL TREN"), ("🪁", "LA COMETA"), ("🎷", "EL SAXOFÓN"),
             ("🍗", "EL MUSLITO"), ("🦆", "EL PATO"), ("🐿️", "LA ARDILLA"), ("🍾", "EL CHAMPÁN"),
             ("🎸", "LA GUITARRA"), ("🔦", "LA LINTERNA")]]
IMPOSIBLE2 = [("🧸", "peq:🧸", 0, "EL OSITO", "¡ERA MÁS PEQUEÑO!"), ("🎂", "tono10:🎂", 0, "LA TARTA",
                                                                    "¡ERA DE OTRO COLOR!"),
              ("🎷", "rot:🎷", 0, "EL SAXOFÓN", "¡ESTABA GIRADO!"), ("🍇", "peq:🍇", 0, "EL RACIMO",
                                                                    "¡ERA MÁS PEQUEÑO!"),
              ("👑", "tono10:👑", 0, "LA CORONA", "¡ERA DE OTRO COLOR!"), ("🐈", "flip:🐈", 0, "EL GATO",
                                                                         "¡ESTABA AL REVÉS!"),
              ("🚂", "rot:🚂", 0, "EL TREN", "¡ESTABA TORCIDO!"), ("🍓", "peq:🍓", 0, "LA FRESA", "¡ERA MÁS PEQUEÑA!"),
              ("🧁", "tono10:🧁", 0, "LA MAGDALENA", "¡ERA DE OTRO COLOR!"), ("🦆", "flip:🦆", 0, "EL PATO",
                                                                            "¡ESTABA AL REVÉS!")]
ESCENAS2 = [("CENA DE NOCHEBUENA", (95, 30, 40), (150, 60, 60), (205, 165, 120), ["🕯️", "⭐", "🔔", "🎀", "🌟"],
             ["🍗", "🍷", "🥂", "🍾", "🧀", "🥖", "🍇", "🍰", "🎂", "🍪", "🍊", "🥧", "🍤", "🍞"]),
            ("FIESTA DE FIN DE AÑO", (25, 15, 60), (80, 40, 130), (60, 35, 95), ["🎆", "🎇", "🌙", "⭐", "🎈"],
             ["🎉", "🎊", "🥳", "🍾", "🥂", "🎩", "👑", "🎁", "🎵", "🍇", "🕛", "🎶", "💃", "🕺"]),
            ("BOSQUE DE INVIERNO", (120, 175, 220), (205, 228, 248), (240, 246, 255), ["☁️", "🦅", "⭐", "❄️", "🐦"],
             ["🌲", "🦊", "🐺", "🦌", "🐿️", "🦉", "🐻", "🐇", "🍄", "🌳", "⛺", "🔥", "🌰", "🐾"])]
NO_COLOR |= {"🕛", "🐇", "🎩", "🎵", "🎶"}

# ---------- edición 3: Especial Año Nuevo ----------
FACIL3 = [("🕛", "🕐", 8, "EL RELOJ", "¡MARCABA LA UNA!"), ("🥂", "🍻", 8, "EL BRINDIS", "¡ERAN JARRAS!"),
          ("🍇", "🍒", 8, "EL RACIMO", "¡ERAN CEREZAS!"), ("🌕", "🌝", 8, "LA LUNA", "¡TENÍA CARA!"),
          ("🍾", "🍶", 8, "LA BOTELLA", "¡ERA SAKE!"), ("🌟", "✨", 8, "LA ESTRELLA", "¡ERAN CHISPAS!"),
          ("🥳", "🤩", 8, "LA CARITA", "¡TENÍA ESTRELLAS!"), ("🍀", "☘️", 8, "EL TRÉBOL", "¡TENÍA 3 HOJAS!"),
          ("🐇", "🐰", 8, "EL CONEJO", "¡ERA SU CARITA!"), ("🎵", "🎶", 8, "LA NOTA", "¡ERAN MÁS NOTAS!")]
MEDIO3 = [(e, "tono20:" + e, 8, n, "¡ERA DE OTRO COLOR!") for e, n in
          [("🧨", "EL PETARDO"), ("🎯", "LA DIANA"), ("🏆", "EL TROFEO"), ("💎", "EL DIAMANTE"),
           ("🍒", "LA CEREZA"), ("🍉", "LA SANDÍA"), ("🧃", "EL ZUMO"), ("🎒", "LA MOCHILA"),
           ("📕", "EL LIBRO"), ("🥗", "LA ENSALADA")]]
DIFICIL3 = [(e, "flip:" + e, 14, n, "¡ESTABA AL REVÉS!") for e, n in
            [("🚀", "EL COHETE"), ("🚴", "EL CICLISTA"), ("🏃", "EL CORREDOR"), ("📣", "EL MEGÁFONO"),
             ("🦒", "LA JIRAFA"), ("🐢", "LA TORTUGA"), ("🛵", "LA MOTO"), ("✈️", "EL AVIÓN"),
             ("🔑", "LA LLAVE"), ("🥕", "LA ZANAHORIA")]]
IMPOSIBLE3 = [("🏆", "peq:🏆", 0, "EL TROFEO", "¡ERA MÁS PEQUEÑO!"), ("💎", "tono10:💎", 0, "EL DIAMANTE",
                                                                     "¡ERA DE OTRO COLOR!"),
              ("🚀", "rot:🚀", 0, "EL COHETE", "¡ESTABA GIRADO!"), ("🍀", "peq:🍀", 0, "EL TRÉBOL", "¡ERA MÁS PEQUEÑO!"),
              ("🧨", "tono10:🧨", 0, "EL PETARDO", "¡ERA DE OTRO COLOR!"), ("🐢", "flip:🐢", 0, "LA TORTUGA",
                                                                           "¡ESTABA AL REVÉS!"),
              ("🔑", "rot:🔑", 0, "LA LLAVE", "¡ESTABA TORCIDA!"), ("🍒", "peq:🍒", 0, "LA CEREZA", "¡ERA MÁS PEQUEÑA!"),
              ("🎯", "tono10:🎯", 0, "LA DIANA", "¡ERA DE OTRO COLOR!"), ("🦒", "flip:🦒", 0, "LA JIRAFA",
                                                                       "¡ESTABA AL REVÉS!")]
ESCENAS3 = [("CAMPANADAS EN LA PLAZA", (20, 20, 55), (55, 45, 110), (120, 110, 130), ["🎆", "🎇", "🌙", "⭐", "✨"],
             ["🕛", "🍇", "🥂", "🔔", "🏛️", "🧣", "🧤", "🎈", "📸", "🍾", "🕺", "💃", "🎺", "🐕"]),
            ("PROPÓSITOS DE AÑO NUEVO", (60, 130, 90), (140, 200, 150), (235, 225, 200), ["☀️", "☁️", "🐦", "🎯", "⭐"],
             ["🏋️", "📚", "🥗", "🍎", "🚴", "🧘", "📝", "💪", "🎸", "✈️", "🥕", "🏃", "💧", "🎒"]),
            ("NIEVE EN LA MONTAÑA", (90, 140, 200), (190, 215, 240), (245, 248, 255), ["☁️", "🦅", "⭐", "❄️", "🌙"],
             ["🏔️", "🦊", "🏂", "⛄", "🌲", "🛷", "🧤", "🧣", "☕", "🏠", "🐧", "🦌", "🔥", "🎿"])]
NO_COLOR |= {"☕", "📝", "🏛️", "🏔️"}
EDICION = "EDICIÓN NAVIDAD"
MINI = ("A MAMÁ NOEL", "🎅", "🤶", ROJO, "NAVIDAD", VERDE)


def usar_edicion(num):
    """La 2 cambia todos los emojis, escenas, textos, miniatura y el orden de la música."""
    global FASES, ESCENAS, EDICION, MINI, TITULO, DESCRIPCION, LISTA
    if num == 3:
        FASES = [("FÁCIL", (40, 170, 90), 5, 12, 6, 1, FACIL3),
                 ("MEDIO", (30, 120, 220), 6, 14, 7, 2, MEDIO3),
                 ("DIFÍCIL", (225, 60, 60), 8, 16, 8, 3, DIFICIL3),
                 ("IMPOSIBLE", (125, 60, 205), 10, 18, 9, 4, IMPOSIBLE3)]
        ESCENAS = ESCENAS3
        EDICION = "ESPECIAL AÑO NUEVO"
        MINI = ("EL RELOJ", "🕛", "🕐", (215, 140, 20), "AÑO NUEVO", ROJO)
        LISTA = LISTA[4:] + LISTA[:4]
        TITULO = "Encuentra el Diferente 🥂 Especial Año Nuevo | Fácil, Medio, Difícil, IMPOSIBLE | Quiz de Emojis"
        DESCRIPCION = DESCRIPCION.replace(
            "🎄 ¡Bienvenido al reto de Navidad de Reto en 5!", "🥂 ¡Despide el año con el reto de Año Nuevo de Reto en 5!"
        ).replace("quiz de emojis navideño", "quiz de emojis de Año Nuevo").replace(
            "4 dificultades: fácil, medio, difícil y experto. Busca a Mamá Noel entre los Papá Noel, el reno raro, "
            "el regalo de otro color…", "4 dificultades: fácil, medio, difícil e IMPOSIBLE. Busca el reloj que marca "
            "la una, el trébol de la suerte, el cohete al revés…").replace(
            "dos imágenes de Navidad.", "dos imágenes: las campanadas en la plaza, los propósitos de año nuevo y la "
            "nieve en la montaña.").replace("#Navidad", "#AñoNuevo #Nochevieja")
        return
    if num != 2:
        return
    FASES = [("FÁCIL", (40, 170, 90), 5, 12, 6, 1, FACIL2),
             ("MEDIO", (30, 120, 220), 6, 14, 7, 2, MEDIO2),
             ("DIFÍCIL", (225, 60, 60), 8, 16, 8, 3, DIFICIL2),
             ("IMPOSIBLE", (125, 60, 205), 10, 18, 9, 4, IMPOSIBLE2)]
    ESCENAS = ESCENAS2
    EDICION = "ESPECIAL NOCHEBUENA"
    MINI = ("EL PELUCHE", "🐻", "🧸", (30, 120, 220), "IMPOSIBLE", (125, 60, 205))
    LISTA = LISTA[2:] + LISTA[:2]
    TITULO = "Encuentra el Diferente 🎅 Especial Nochebuena | Fácil, Medio, Difícil, IMPOSIBLE | Quiz de Emojis"
    DESCRIPCION = DESCRIPCION.replace(
        "🎄 ¡Bienvenido al reto de Navidad de Reto en 5!", "🎅 ¡Llega el especial de Nochebuena de Reto en 5!").replace(
        "4 dificultades: fácil, medio, difícil y experto. Busca a Mamá Noel entre los Papá Noel, el reno raro, "
        "el regalo de otro color…", "4 dificultades: fácil, medio, difícil e IMPOSIBLE. Busca el peluche entre los "
        "osos, el gato al revés, la tarta de otro color…").replace(
        "dos imágenes de Navidad.", "dos imágenes: la cena de Nochebuena, la fiesta de fin de año y el bosque "
        "de invierno.").replace("#Navidad", "#Navidad #Nochebuena")


PW, PH = 880, 760
PX = [(W // 2 - PW - 30), (W // 2 + 30)]
PY = 200


class Diferencias:
    def __init__(self, escena, semilla):
        nombre, c1, c2, suelo, cielo_em, suelo_em = escena
        self.nombre = nombre
        rnd = random.Random(semilla)
        base = Image.new("RGBA", (PW, PH))
        d = ImageDraw.Draw(base)
        hz = int(PH * 0.42)
        for y in range(hz):
            k = y / hz
            d.line([(0, y), (PW, y)], fill=tuple(int(c1[i] + (c2[i] - c1[i]) * k) for i in range(3)))
        d.rectangle([0, hz, PW, PH], fill=suelo)
        for _ in range(6):
            x = rnd.randrange(-100, PW)
            d.ellipse([x, hz - 30, x + rnd.randrange(260, 480), hz + 60], fill=suelo)
        objetos = []

        def libre(x, y, r):
            return all((x - ox) ** 2 + (y - oy) ** 2 > (r + ol / 2 + 8) ** 2 for _, ox, oy, ol in objetos)
        for em in rnd.sample(cielo_em, 4):
            for _ in range(60):
                lado = rnd.randrange(80, 120)
                x, y = rnd.randrange(70, PW - 70), rnd.randrange(60, hz - 50)
                if libre(x, y, lado / 2):
                    objetos.append((em, x, y, lado))
                    break
        for em in suelo_em:
            for _ in range(80):
                lado = rnd.randrange(90, 140)
                x, y = rnd.randrange(70, PW - 70), rnd.randrange(hz + 40, PH - 60)
                if libre(x, y, lado / 2):
                    objetos.append((em, x, y, lado))
                    break
        objetos.sort(key=lambda o: o[2])
        candidatos = [i for i, o in enumerate(objetos) if o[3] >= 90]
        rnd.shuffle(candidatos)
        elegidos = []
        for i in candidatos:
            if all(abs(objetos[i][1] - objetos[j][1]) + abs(objetos[i][2] - objetos[j][2]) > 220 for j in elegidos):
                elegidos.append(i)
            if len(elegidos) == 3:
                break
        tipos = rnd.sample(["quitar", "color", "grande", "color", "flip"], 3)
        self.izq, self.der = base.copy(), base.copy()
        self.marcas = []
        for i, (em, x, y, lado) in enumerate(objetos):
            s = sprite(em, lado)
            self.izq.alpha_composite(s, (x - s.width // 2, y - s.height // 2))
            if i in elegidos:
                tipo = tipos[elegidos.index(i)]
                if tipo == "color" and em in NO_COLOR:
                    tipo = "grande"
                self.marcas.append((x, y, int(lado * 0.75)))
                if tipo == "quitar":
                    continue
                if tipo == "color":
                    s = tono(s, rnd.choice([110, 150, 200]))
                if tipo == "flip":
                    s = ImageOps.mirror(s)
                if tipo == "grande":
                    s = s.resize((int(s.width * 1.4), int(s.height * 1.4)), Image.LANCZOS)
            self.der.alpha_composite(s, (x - s.width // 2, y - s.height // 2))
        self.izq, self.der = [self.redondear(im) for im in (self.izq, self.der)]

    @staticmethod
    def redondear(im):
        m = Image.new("L", im.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], 34, fill=255)
        out = Image.new("RGBA", im.size, (0, 0, 0, 0))
        out.paste(im, (0, 0), m)
        return out


_sombra_dif = None


def pintar_diferencias(img, dif, ts, revela_ts=None):
    global _sombra_dif
    if _sombra_dif is None:
        s = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for px in PX:
            ImageDraw.Draw(s).rounded_rectangle([px - 10, PY - 10, px + PW + 10, PY + PH + 22], 40,
                                                fill=(0, 0, 0, 100))
        s = s.filter(ImageFilter.GaussianBlur(14))
        for px in PX:
            ImageDraw.Draw(s).rounded_rectangle([px - 10, PY - 10, px + PW + 10, PY + PH + 10], 40,
                                                fill=(255, 255, 255, 255))
        _sombra_dif = s
    img.alpha_composite(_sombra_dif)
    e = suave(ts / 0.35)
    for px, im in zip(PX, (dif.izq, dif.der)):
        if e < 1:
            im = im.copy()
            im.putalpha(im.getchannel("A").point(lambda v: int(v * e)))
        img.alpha_composite(im, (px, PY))
    if revela_ts is not None:
        d = ImageDraw.Draw(img, "RGBA")
        for k, (x, y, r) in enumerate(dif.marcas):
            e = suave((revela_ts - k * 0.6) / 0.25)
            if e <= 0:
                continue
            rr = int(r * (1.4 - 0.4 * e))
            for px in PX:
                d.ellipse([px + x - rr, PY + y - rr, px + x + rr, PY + y + rr], outline=(255, 40, 60, int(255 * e)),
                          width=10)


# ---------- guion ----------
def guion(por_fase, n_dif, semilla, final):
    rnd = random.Random(semilla)
    partes = [("titulo", None, 5.0), ("parte", 1, 2.4)]
    niveles, difs = [], []
    for fi, fase in enumerate(FASES):
        partes.append(("fase", fi, 2.0))
        for k in rnd.sample(range(len(fase[6])), por_fase):
            niveles.append(Rejilla(fase[6][k], fase[3], fase[4], rnd.randrange(10 ** 6)))
            n = len(niveles)
            partes += [("carta", (fi, n), CARTA), ("cuenta", (fi, n), fase[2]), ("revela", (fi, n), REVELA)]
    partes.append(("parte", 2, 2.4))
    orden = rnd.sample(range(len(ESCENAS)), len(ESCENAS))
    for k in range(n_dif):
        difs.append(Diferencias(ESCENAS[orden[k % len(orden)]], rnd.randrange(10 ** 6)))
        partes += [("dif", k, SEG_DIF), ("dif_revela", k, REVELA_DIF)]
    partes += [("fin", None, 7.0), ("pantalla_final", None, final)]
    return partes, niveles, difs


HZ = 44100                      # audio a calidad de CD y en estéreo (antes 22 kHz mono: sonaba apagado)
LISTA = ["a_huevo.mp3", "gran_sentimiento.mp3", "trabaja_duro.mp3", "fuego_en_la_playa.mp3",
         "fin_de_la_noche.mp3"]
CRUCE = 2.0                     # segundos de fundido cruzado entre canciones


def cargar_mp3(nombre):
    crudo = subprocess.run([reels.FFMPEG, "-v", "error", "-i", str(MUSICA / nombre), "-f", "s16le", "-ac", "2",
                            "-ar", str(HZ), "-"], capture_output=True, check=True).stdout
    s = np.frombuffer(crudo, dtype=np.int16).astype(np.float32).reshape(-1, 2) / 32768
    sonido = np.nonzero(np.abs(s).max(axis=1) > 0.02)[0]          # sin el silencio del principio y del final
    return s[sonido[0]:sonido[-1]]


def lista_musica(t0, t1, primera, cache):
    """Canciones enteras, una detrás de otra con fundido cruzado: nunca se corta ni se repite un trozo en bucle."""
    n = int((t1 - t0) * HZ)
    out, pos, k = np.zeros((n, 2), np.float32), 0, primera
    cruce = int(CRUCE * HZ)
    while pos < n:
        s = cache.setdefault(LISTA[k % len(LISTA)], None)
        if s is None:
            s = cache[LISTA[k % len(LISTA)]] = cargar_mp3(LISTA[k % len(LISTA)])
        s = s.copy()
        if pos > 0:
            s[:cruce] *= np.linspace(0, 1, cruce)[:, None]
        s[-cruce:] *= np.linspace(1, 0, cruce)[:, None]
        m = min(len(s), n - pos)
        out[pos:pos + m] += s[:m]
        pos += len(s) - cruce
        k += 1
    fin = int(2.5 * HZ)
    out[-fin:] *= np.linspace(1, 0, fin)[:, None]
    return out, k


def a_estereo(son, vol=1.0):
    """Los efectos se generan a 22 kHz: se pasan a 44,1 kHz con interpolación y a los dos canales."""
    son = np.asarray(son, dtype=np.float32)
    x = np.interp(np.arange(int(len(son) * HZ / TASA)) * TASA / HZ, np.arange(len(son)), son)
    return np.repeat((x * vol)[:, None], 2, axis=1).astype(np.float32)


def guardar_wav(pista, ruta):
    import wave
    pista = pista / max(1e-6, np.abs(pista).max()) * 0.97
    with wave.open(ruta, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(HZ)
        w.writeframes((pista * 32767).astype("<i2").tobytes())


def render(salida, por_fase, n_dif, semilla, final=20.0):
    partes, niveles, difs = guion(por_fase, n_dif, semilla, final)
    total = sum(p[2] for p in partes)
    n_aud = int((total + 1) * HZ)
    efectos = np.zeros((n_aud, 2), np.float32)

    def poner(son, t, vol=1.0):
        son = a_estereo(son, vol)
        i = int(t * HZ)
        k = min(len(son), n_aud - i)
        if k > 0:
            efectos[i:i + k] += son[:k]

    marcas, t, t_p2 = [], 0.0, None
    for tipo, info, dur in partes:
        if tipo in ("parte", "fase"):
            poner(reels.whoosh(0.35, 0.12), t, 2.2)
            if tipo == "parte" and info == 2:
                t_p2 = t
        elif tipo == "carta":
            poner(reels.whoosh(0.25, 0.06), t, 2.2)
        elif tipo == "cuenta":
            for s in range(int(dur)):
                poner(retos.tic(s >= dur - 3, 0.07), t + s, 2.2)
        elif tipo in ("revela", "dif_revela"):
            for k in range(3 if tipo == "dif_revela" else 1):
                poner(reels.ding(0.09), t + k * 0.6, 2.5)
        marcas.append((tipo, info, t, dur))
        t += dur
    # música: una tanda de canciones para la parte 1 y otra que arranca con canción nueva en la parte 2
    cache = {}
    mus = np.zeros((n_aud, 2), np.float32)
    a, siguiente = lista_musica(0, t_p2 + 0.6, 0, cache)
    mus[:len(a)] += a
    b, _ = lista_musica(t_p2, total, siguiente, cache)
    b[:int(0.6 * HZ)] *= np.linspace(0, 1, int(0.6 * HZ))[:, None]
    i = int(t_p2 * HZ)
    mus[i:i + len(b)] += b[:n_aud - i]
    # la música baja un poco mientras se busca y sube en las soluciones y las transiciones
    gan = np.full(n_aud, 0.62, np.float32)
    for tipo, info, t0, dur in marcas:
        if tipo in ("cuenta", "dif"):
            gan[int(t0 * HZ):int((t0 + dur) * HZ)] = 0.45
    k = int(0.25 * HZ)
    gan = np.convolve(gan, np.ones(k, np.float32) / k, mode="same")
    pista = mus * gan[:, None] + efectos

    salida.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wav = f"{tmp}/a.wav"
        guardar_wav(pista, wav)
        ff = subprocess.Popen([reels.FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                               "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a",
                               "-af", "alimiter=limit=0.89:level=false", "-c:v", "libx264", "-preset",
                               "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k",
                               "-ar", str(HZ), "-t", f"{total:.2f}", "-movflags", "+faststart", str(salida)],
                              stdin=subprocess.PIPE)
        i = 0
        for n in range(int(total * FPS)):
            tg = n / FPS
            while i + 1 < len(marcas) and tg >= marcas[i + 1][2]:
                i += 1
            tipo, info, t0, dur = marcas[i]
            img = frame(tipo, info, tg - t0, dur, niveles, difs)
            ff.stdin.write(img.convert("RGB").tobytes())
        ff.stdin.close()
        if ff.wait() != 0:
            sys.exit("ffmpeg falló")
    print(f"OK {salida.name}: {total / 60:.1f} min, {len(niveles)} niveles + {len(difs)} imágenes de diferencias")
    return partes


def frame(tipo, info, ts, dur, niveles, difs):
    if tipo == "titulo":
        img = fondo(ROJO)
        d = ImageDraw.Draw(img, "RGBA")
        mascota(img, W // 2, 175, max(10, int(95 * rebote(ts / 0.5))))
        e1, e2, e3 = suave((ts - 0.3) / 0.5), suave((ts - 0.7) / 0.5), suave((ts - 1.2) / 0.5)
        texto(d, (W // 2, 330), CANAL, 46, color=(255, 255, 255, int(230 * e1)), sombra=False)
        texto(d, (W // 2, 455 + int(40 * (1 - e1))), "ENCUENTRA EL DIFERENTE", 150,
              color=(255, 255, 255, int(255 * e1)))
        if e2 > 0:
            pastilla(d, W // 2, 620 + int(30 * (1 - e2)), EDICION, 92, VERDE, int(255 * e2))
        if e3 > 0:
            pastilla(d, W // 2 - 400, 800, f"{len(niveles)} NIVELES · 4 DIFICULTADES", 46, BLANCO, int(255 * e3),
                     texto_col=ROJO)
            pastilla(d, W // 2 + 400, 800, f"+ {len(difs)} BUSCA LAS DIFERENCIAS", 46, BLANCO, int(255 * e3),
                     texto_col=ROJO)
        if ts > 2.0:
            texto(d, (W // 2, 950), "Apunta tus aciertos: al final te decimos tu nivel", 46,
                  color=(255, 255, 255, int(220 * suave((ts - 2.0) / 0.5))), sombra=False)
        return img
    if tipo == "parte":
        img = fondo(ROJO if info == 1 else COLOR_P2)
        d = ImageDraw.Draw(img, "RGBA")
        e = rebote(ts / 0.45)
        mascota(img, W // 2, 260, 85)
        texto(d, (W // 2, 440), f"PARTE {info}", 80, sombra=False)
        titulo = "ENCUENTRA EL DIFERENTE" if info == 1 else "BUSCA LAS 3 DIFERENCIAS"
        texto(d, (W // 2, 590), titulo, int(140 * (0.8 + 0.2 * e)), color=AMARILLO, borde=4)
        sub = "Un emoji no es como los demás" if info == 1 else f"Tienes {SEG_DIF} segundos por imagen"
        texto(d, (W // 2, 740), sub, 56, sombra=False)
        return img
    if tipo == "fase":
        nom, col, seg, _, _, est, _ = FASES[info]
        img = fondo(col)
        d = ImageDraw.Draw(img, "RGBA")
        e = rebote(ts / 0.45)
        texto(d, (W // 2, 330), "DIFICULTAD", 70, sombra=False)
        texto(d, (W // 2, 500), nom, int(220 * (0.75 + 0.25 * e)), borde=6)
        estrellas(d, W // 2, 680, 46, est)
        texto(d, (W // 2, 820), f"{seg} segundos por nivel", 56, sombra=False)
        return img
    if tipo in ("dif", "dif_revela"):
        dif = difs[info]
        img = fondo(COLOR_P2)
        pintar_diferencias(img, dif, ts if tipo == "dif" else 1.0, ts if tipo == "dif_revela" else None)
        d = ImageDraw.Draw(img, "RGBA")
        if tipo == "dif":
            cabecera(img, d, None, info + 1, [("BUSCA LAS ", OSCURO), ("3 DIFERENCIAS", COLOR_P2)], COLOR_P2)
            barra(d, SEG_DIF - ts, SEG_DIF)
        else:
            cabecera(img, d, None, info + 1, [("¡AQUÍ ESTABAN ", OSCURO), ("LAS 3", COLOR_P2), ("!", OSCURO)],
                     COLOR_P2)
            texto(d, (W // 2, BAR_Y - 5), "¿Cuántas encontraste? Suma 1 por cada una", 48)
        return img
    if tipo == "fin":
        img = fondo(ROJO)
        d = ImageDraw.Draw(img, "RGBA")
        texto(d, (W // 2, 140), "¿CUÁNTOS ACIERTOS HAS TENIDO?", 96, color=AMARILLO, borde=4)
        maximo = len(niveles) + 3 * len(difs)
        c = [maximo // 4, maximo // 2, (3 * maximo) // 4]
        tramos = [(f"0 - {c[0]}", "BUENA VISTA", (90, 110, 160)),
                  (f"{c[0] + 1} - {c[1]}", "OJO RÁPIDO", (40, 170, 90)),
                  (f"{c[1] + 1} - {c[2]}", "VISTA DE ÁGUILA", (30, 120, 220)),
                  (f"{c[2] + 1} - {maximo}", "GENIO VISUAL", (125, 60, 205))]
        for j, (rango, nombre, col) in enumerate(tramos):
            e = suave((ts - 0.3 - j * 0.35) / 0.4)
            if e <= 0:
                continue
            y, dx = 320 + j * 150, int(80 * (1 - e))
            d.rounded_rectangle([420 + dx, y - 60, W - 420 + dx, y + 60], 32, fill=(*col, int(255 * e)),
                                outline=(255, 255, 255, int(255 * e)), width=5)
            estrellas(d, 560 + dx, y, 16, j + 1)
            texto(d, (820 + dx, y), rango, 62, color=(255, 255, 255, int(255 * e)), sombra=False)
            texto(d, (1240 + dx, y), nombre, 62, color=(255, 255, 255, int(255 * e)), sombra=False)
        if ts > 2.0:
            texto(d, (W // 2, 960), "Escribe tu puntuación en los comentarios", 52,
                  color=(255, 255, 255, int(240 * suave((ts - 2.0) / 0.5))))
        return img
    if tipo == "pantalla_final":
        # hueco para los elementos de pantalla final de YouTube: un vídeo (izquierda) y suscribirse (derecha)
        img = fondo(VERDE)
        d = ImageDraw.Draw(img, "RGBA")
        texto(d, (W // 2, 140), "¡GRACIAS POR JUGAR!", 110, color=AMARILLO, borde=5)
        texto(d, (W // 2, 250), "¿Te atreves con otro reto?", 58, sombra=False)
        d.rounded_rectangle([180, 360, 1080, 866], 30, fill=(20, 95, 48), outline=BLANCO, width=6)
        texto(d, (630, 613), "SIGUIENTE RETO", 70, color=(255, 255, 255, 200), sombra=False)
        mascota(img, 1450, 560, 190)
        texto(d, (1450, 830), "SUSCRÍBETE", 64, borde=3)
        return img

    fase, n = info
    rej = niveles[n - 1]
    col = FASES[fase][1]
    img = fondo(col)
    d = ImageDraw.Draw(img, "RGBA")
    if tipo == "carta":
        e = rebote(ts / 0.4)
        texto(d, (W // 2, 400), "NIVEL", 90, sombra=False)
        texto(d, (W // 2, 570), str(n), int(260 * (0.7 + 0.3 * e)), borde=7)
        estrellas(d, W // 2, 760, 40, FASES[fase][5])
        texto(d, (W // 2, 870), FASES[fase][0], 64, sombra=False)
        return img
    if tipo == "cuenta":
        rej.entrada(img, ts)
        d = ImageDraw.Draw(img, "RGBA")
        cabecera(img, d, fase, n, [("BUSCA ", OSCURO), (rej.nombre, col), (" DIFERENTE", OSCURO)], col)
        barra(d, FASES[fase][2] - ts, FASES[fase][2])
        return img
    img.alpha_composite(rej.revelada)
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = rej.centro(*rej.pos)
    e = rebote(ts / 0.4)
    s = rej.dist.resize((max(1, int(rej.dist.width * (1 + 0.5 * e))), max(1, int(rej.dist.height * (1 + 0.5 * e)))))
    r = int(rej.celda * (0.62 + 0.25 * e))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 40, 60), width=10)
    img.alpha_composite(s, (cx - s.width // 2, cy - s.height // 2))
    d = ImageDraw.Draw(img, "RGBA")
    cabecera(img, d, fase, n, [(rej.era, col)], col)
    texto(d, (W // 2, BAR_Y - 5), "¿Lo viste? Suma 1 punto", 48)
    return img


def miniatura(destino):
    """1280x720 al estilo de los más vistos: color vivo, título arriba, cuadrícula grande y el distinto a la vista."""
    busca, base, distinto, color, etiqueta, col_et = MINI
    img = fondo(color).resize((1280, 720))
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 0, 1280, 118], fill=(255, 255, 255))
    frase(d, 640, 62, [("ENCUENTRA ", OSCURO), (busca, color)], 1220, 84)
    d.rounded_rectangle([28, 138, 1252, 692], 30, fill=(255, 255, 255))
    cols, filas, lado = 9, 4, 128
    x0, y0 = 640 - cols * lado // 2, 140 + (552 - filas * lado) // 2
    b, dist = sprite(base, 112), sprite(distinto, 112)
    for c in range(cols):
        for f in range(filas):
            s = dist if (c, f) == (6, 2) else b
            img.alpha_composite(s, (x0 + c * lado + (lado - s.width) // 2, y0 + f * lado + (lado - s.height) // 2))
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([1010, 610, 1268, 710], 24, fill=col_et, outline=BLANCO, width=5)
    texto(d, (1139, 660), etiqueta, 52, sombra=False)
    d.rounded_rectangle([12, 610, 270, 710], 24, fill=(125, 60, 205), outline=BLANCO, width=5)
    texto(d, (141, 660), "40 NIVELES", 44, sombra=False)
    img.convert("RGB").save(destino, quality=92)


TITULO = "Encuentra el Diferente 🎄 Edición Navidad | Fácil, Medio, Difícil, Experto | Quiz de Emojis"
DESCRIPCION = """🎄 ¡Bienvenido al reto de Navidad de Reto en 5! ¿Puedes encontrar el emoji diferente en los 40 niveles?

En este quiz de emojis navideño hay 4 dificultades: fácil, medio, difícil y experto. Busca a Mamá Noel entre los Papá Noel, el reno raro, el regalo de otro color… y en la segunda parte, busca las 3 diferencias entre dos imágenes de Navidad.

👀 Apunta tus aciertos y al final descubre tu nivel: buena vista, ojo rápido, vista de águila o genio visual.
💬 Escribe tu puntuación en los comentarios y reta a tu familia y amigos.
🔔 Suscríbete para no perderte el próximo reto.

⏱ Capítulos
0:00 Intro
{capitulos}

Música: Biblioteca de audio de YouTube.

#EncuentraElDiferente #QuizDeEmojis #Navidad #BuscaLasDiferencias #RetoVisual #TestDeVista #Acertijos"""


def textos(destino, partes):
    t, caps = 0.0, []
    for tipo, info, dur in partes:
        m = f"{int(t // 60)}:{int(t % 60):02d}"
        if tipo == "fase":
            caps.append(f"{m} Nivel {FASES[info][0].lower()}")
        elif tipo == "parte" and info == 2:
            caps.append(f"{m} Parte 2: busca las 3 diferencias")
        elif tipo == "fin":
            caps.append(f"{m} ¿Cuántos aciertos has tenido?")
        t += dur
    destino.write_text(f"TÍTULO:\n{TITULO}\n\nDESCRIPCIÓN:\n" + DESCRIPCION.format(capitulos="\n".join(caps)),
                       encoding="utf-8")


if __name__ == "__main__":
    ed = int(sys.argv[sys.argv.index("--ed") + 1]) if "--ed" in sys.argv else 1
    usar_edicion(ed)
    if "--muestra" in sys.argv:
        render(SALIDA / "muestra.mp4", por_fase=2, n_dif=2, semilla=7, final=6.0)
        miniatura(SALIDA / "muestra_miniatura.jpg")
    else:
        num = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 1
        usar_edicion(num)
        partes = render(SALIDA / f"largo_{num:02d}.mp4", por_fase=10, n_dif=10, semilla=100 + num)
        miniatura(SALIDA / f"largo_{num:02d}_miniatura.jpg")
        textos(SALIDA / f"largo_{num:02d}.txt", partes)
