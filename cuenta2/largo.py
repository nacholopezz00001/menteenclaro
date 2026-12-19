"""Vídeo largo de YouTube para «Reto en 5» (horizontal 1920x1080), sin voz: texto y música.
  Parte 1: encuentra el emoji distinto (fácil, difícil, imposible).
  Parte 2: busca las 3 diferencias entre dos imágenes.
Música: reggaeton de la Biblioteca de audio de YouTube, sin atribución (herramientas/musica/LICENCIAS.txt).

    python cuenta2/largo.py --muestra     -> cuenta2/largos/muestra.mp4 (~2 min) + miniatura
    python cuenta2/largo.py 1             -> cuenta2/largos/largo_01.mp4 (~9 min) + miniatura
"""
import math
import random
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import lote
import retos
from retos import AMARILLO, TASA, fuente, sprite
import reels

W, H, FPS = 1920, 1080, 30
SALIDA = retos.BASE / "cuenta2" / "largos"
CANAL = "RETO EN 5"
BLANCO = (255, 255, 255)
# (nombre, color, segundos para buscar, columnas, filas, parejas)
FASES = [("FÁCIL", (46, 196, 110), 6, 10, 7, lote.N1),
         ("DIFÍCIL", (255, 140, 40), 8, 12, 8, lote.N2),
         ("IMPOSIBLE", (150, 70, 230), 10, 14, 9, lote.N3)]
SEG_DIF, REVELA_DIF = 20, 3.2
CARTA, REVELA = 0.7, 1.6
REJ_X, REJ_Y, REJ_W, REJ_H = 70, 70, 1080, 940
PANEL_X = 1220
MUSICA = retos.BASE / "herramientas" / "musica"
PISTAS = {"titulo": "a_huevo.mp3", "p1": "a_huevo.mp3", "p1b": "gran_sentimiento.mp3",
          "p2": "trabaja_duro.mp3", "fin": "fin_de_la_noche.mp3"}


# ---------- dibujo ----------
_fondos = {}


def fondo(tono):
    """Degradado diagonal suave con viñeta: limpio, sin adornos que distraigan."""
    if tono not in _fondos:
        a, b = {"verde": ((18, 70, 80), (30, 30, 90)), "naranja": ((90, 30, 60), (40, 20, 90)),
                "morado": ((40, 15, 90), (12, 10, 40)), "azul": ((20, 40, 110), (10, 90, 130)),
                "titulo": ((25, 20, 80), (110, 20, 110))}[tono]
        g = Image.new("RGB", (64, 36))
        for x in range(64):
            for y in range(36):
                k = (x / 63) * 0.7 + (y / 35) * 0.3
                g.putpixel((x, y), tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3)))
        g = g.resize((W, H), Image.BICUBIC)
        vin = Image.new("L", (W, H), 0)
        ImageDraw.Draw(vin).ellipse([-300, -250, W + 300, H + 250], fill=255)
        vin = vin.filter(ImageFilter.GaussianBlur(160))
        g = Image.composite(g, Image.new("RGB", (W, H), (6, 6, 18)), vin)
        _fondos[tono] = g.convert("RGBA")
    return _fondos[tono].copy()


TONO_FASE = ["verde", "naranja", "morado"]


def texto(d, xy, s, tam, color=BLANCO, borde=0, ancla="mm", sombra=True):
    f = fuente(tam)
    if sombra:
        d.text((xy[0] + 4, xy[1] + 6), s, font=f, fill=(0, 0, 0, 110), anchor=ancla)
    d.text(xy, s, font=f, fill=color, anchor=ancla, stroke_width=borde, stroke_fill=(0, 0, 0))


def pastilla(d, cx, cy, s, tam, color, alfa=255):
    f = fuente(tam)
    w = d.textlength(s, font=f)
    d.rounded_rectangle([cx - w / 2 - 34, cy - tam * 0.7, cx + w / 2 + 34, cy + tam * 0.7], int(tam * 0.7),
                        fill=(*color, alfa))
    d.text((cx, cy), s, font=f, fill=(255, 255, 255, alfa), anchor="mm")


def suave(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


class Rejilla:
    def __init__(self, base, distinto, giro, cols, filas, semilla):
        self.cols, self.filas = cols, filas
        self.celda = min(REJ_W // cols, REJ_H // filas)
        self.x0 = REJ_X + (REJ_W - self.celda * cols) // 2
        self.y0 = REJ_Y + (REJ_H - self.celda * filas) // 2
        rnd = random.Random(semilla)
        self.pos = (rnd.randrange(1, cols - 1), rnd.randrange(1, filas - 1))
        lado = int(self.celda * 0.84)
        b, self.dist = sprite(base, lado), sprite(distinto, lado)
        self.capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.tenue = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        bt = b.copy()
        bt.putalpha(bt.getchannel("A").point(lambda v: v * 0.2))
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
        caja = [self.x0 - 24, self.y0 - 24, self.x0 + self.celda * cols + 24, self.y0 + self.celda * filas + 24]
        sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sombra).rounded_rectangle([caja[0], caja[1] + 14, caja[2], caja[3] + 14], 36,
                                                 fill=(0, 0, 0, 110))
        self.panel = sombra.filter(ImageFilter.GaussianBlur(18))
        ImageDraw.Draw(self.panel).rounded_rectangle(caja, 36, fill=(250, 250, 252, 255))
        self.completa = Image.alpha_composite(self.panel, self.capa)
        self.revelada = Image.alpha_composite(self.panel, self.tenue)

    def centro(self, c, f):
        return self.x0 + c * self.celda + self.celda // 2, self.y0 + f * self.celda + self.celda // 2

    def entrada(self, img, ts):
        """La cuadrícula aparece fila a fila, con un fundido suave."""
        img.alpha_composite(self.panel)
        for f in range(self.filas):
            e = suave((ts - f * 0.25 / self.filas) / 0.2)
            if e <= 0:
                continue
            y0 = self.y0 + f * self.celda
            tira = self.capa.crop((0, y0 - 10, PANEL_X - 20, y0 + self.celda + 10))
            if e < 1:
                tira.putalpha(tira.getchannel("A").point(lambda v, e=e: int(v * e)))
            img.alpha_composite(tira, (0, y0 - 10 + int(18 * (1 - e))))


def reloj(d, cx, cy, r, quedan, seg):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(0, 0, 0, 90))
    d.arc([cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8], 0, 360, fill=(255, 255, 255, 40), width=16)
    color = AMARILLO if quedan <= 2 else BLANCO
    d.arc([cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8], -90, -90 + 360 * max(0.0, quedan / seg), fill=color,
          width=16)
    texto(d, (cx, cy), str(max(1, math.ceil(quedan))), int(r * 1.05), color=color, sombra=False)


def columna(d, n_nivel, total, fase, quedan=None, seg=None):
    cx = (PANEL_X + W) // 2
    texto(d, (cx, 80), CANAL, 38, color=(255, 255, 255, 200), sombra=False)
    texto(d, (cx, 200), f"NIVEL {n_nivel}", 116)
    texto(d, (cx, 290), f"de {total}", 42, color=(255, 255, 255, 190), sombra=False)
    nombre, col = FASES[fase][:2]
    pastilla(d, cx, 390, nombre, 54, col)
    if quedan is not None:
        reloj(d, cx, 650, 150, quedan, seg)
    x0, x1, y = PANEL_X + 50, W - 60, 960
    d.rounded_rectangle([x0, y - 10, x1, y + 10], 10, fill=(255, 255, 255, 45))
    d.rounded_rectangle([x0, y - 10, x0 + max(20, (x1 - x0) * (n_nivel - 1) / total), y + 10], 10, fill=AMARILLO)


# ---------- busca las diferencias ----------
# escenas: (nombre, cielo arriba, cielo abajo, suelo, emojis del cielo, emojis del suelo)
ESCENAS = [("PLAYA", (90, 190, 255), (190, 235, 255), (245, 215, 150), ["☀️", "☁️", "🕊", "🪁", "🎈"],
            ["🏖", "🌴", "🦀", "🐚", "⛱", "🏐", "🍉", "🩴", "🐢", "🪣", "🍹", "🦩", "⛵", "🌺"]),
           ("GRANJA", (120, 200, 255), (210, 240, 255), (120, 200, 90), ["☀️", "☁️", "🐦", "🦅", "🎈"],
            ["🐄", "🐖", "🐑", "🐔", "🌻", "🚜", "🌳", "🐴", "🥕", "🐓", "🏡", "🐕", "🌽", "🐇"]),
           ("ESPACIO", (10, 10, 40), (40, 20, 90), (90, 80, 120), ["🌙", "⭐", "🪐", "☄️", "🛸"],
            ["🚀", "👽", "🛰", "🌍", "🌑", "🔭", "🤖", "🌟", "🪨", "🛸", "🌕", "💫", "👾", "🌠"]),
           ("CIUDAD", (255, 170, 120), (255, 220, 170), (150, 150, 160), ["☀️", "☁️", "🚁", "✈️", "🎈"],
            ["🏢", "🏬", "🚕", "🚌", "🚦", "🌳", "🚲", "🏪", "🛴", "🚗", "🏦", "🐕", "🍦", "🚒"]),
           ("FONDO DEL MAR", (20, 120, 200), (10, 60, 130), (220, 200, 140), ["🐠", "🫧", "🐟", "🪼", "🐬"],
            ["🐙", "🐡", "🦀", "🐚", "🪸", "🐠", "🦑", "🐢", "🦈", "🐳", "⚓", "🐟", "🦞", "🌿"])]
PW, PH = 880, 760                    # tamaño de cada imagen
PX = [(W // 2 - PW - 30), (W // 2 + 30)]
PY = 200


def tono(img, grados):
    """Cambia el color de un emoji (gira el tono): una diferencia que se ve, pero hay que buscarla."""
    r, g, b, a = img.split()
    h, s, v = Image.merge("RGB", (r, g, b)).convert("HSV").split()
    h = h.point(lambda x: (x + int(grados / 360 * 255)) % 256)
    out = Image.merge("HSV", (h, s, v)).convert("RGB").convert("RGBA")
    out.putalpha(a)
    return out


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
        for _ in range(6):   # ondulación suave del suelo
            x = rnd.randrange(-100, PW)
            d.ellipse([x, hz - 30, x + rnd.randrange(260, 480), hz + 60], fill=suelo)
        objetos = []   # (emoji, x, y, lado)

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
        objetos.sort(key=lambda o: o[2])   # los de abajo, delante
        candidatos = [i for i, o in enumerate(objetos) if o[3] >= 90]
        rnd.shuffle(candidatos)
        elegidos = []
        for i in candidatos:
            if all(abs(objetos[i][1] - objetos[j][1]) + abs(objetos[i][2] - objetos[j][2]) > 220 for j in elegidos):
                elegidos.append(i)
            if len(elegidos) == 3:
                break
        tipos = rnd.sample(["quitar", "color", "grande", "color"], 3)
        self.izq, self.der = base.copy(), base.copy()
        self.marcas = []
        for i, (em, x, y, lado) in enumerate(objetos):
            s = sprite(em, lado)
            self.izq.alpha_composite(s, (x - s.width // 2, y - s.height // 2))
            if i in elegidos:
                tipo = tipos[elegidos.index(i)]
                self.marcas.append((x, y, int(lado * 0.75)))
                if tipo == "quitar":
                    continue
                if tipo == "color":
                    s = tono(s, rnd.choice([110, 150, 200]))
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
            ImageDraw.Draw(s).rounded_rectangle([px, PY + 14, px + PW, PY + PH + 14], 34, fill=(0, 0, 0, 120))
        _sombra_dif = s.filter(ImageFilter.GaussianBlur(16))
    img.alpha_composite(_sombra_dif)
    e = suave(ts / 0.4)
    for px, im in zip(PX, (dif.izq, dif.der)):
        img.alpha_composite(im, (px, PY + int(30 * (1 - e))))
    if revela_ts is not None:
        d = ImageDraw.Draw(img, "RGBA")
        for k, (x, y, r) in enumerate(dif.marcas):
            e = suave((revela_ts - k * 0.6) / 0.25)
            if e <= 0:
                continue
            rr = int(r * (1.4 - 0.4 * e))
            for px in PX:
                d.ellipse([px + x - rr, PY + y - rr, px + x + rr, PY + y + rr], outline=(*AMARILLO, int(255 * e)),
                          width=9)


# ---------- guion ----------
def guion(por_fase, n_dif, semilla):
    rnd = random.Random(semilla)
    partes = [("titulo", None, 6.0), ("parte", 1, 2.6)]
    niveles, difs = [], []
    total_niv = len(FASES) * por_fase
    for fi, (nombre, col, seg, cols, filas, parejas) in enumerate(FASES):
        partes.append(("fase", fi, 2.0))
        for k in rnd.sample(range(len(parejas)), por_fase):
            b, dd, giro = parejas[k]
            niveles.append(Rejilla(b, dd, giro, cols, filas, rnd.randrange(10 ** 6)))
            n = len(niveles)
            partes += [("carta", (fi, n), CARTA), ("cuenta", (fi, n), seg), ("revela", (fi, n), REVELA)]
    partes.append(("parte", 2, 2.6))
    escenas = [ESCENAS[i % len(ESCENAS)] for i in rnd.sample(range(len(ESCENAS)), len(ESCENAS))]
    for k in range(n_dif):
        difs.append(Diferencias(escenas[k % len(escenas)], rnd.randrange(10 ** 6)))
        partes += [("dif", k, SEG_DIF), ("dif_revela", k, REVELA_DIF)]
    partes.append(("fin", None, 8.0))
    return partes, niveles, difs, total_niv


def cargar_mp3(nombre):
    crudo = subprocess.run([reels.FFMPEG, "-v", "error", "-i", str(MUSICA / nombre), "-f", "s16le", "-ac", "1",
                            "-ar", str(TASA), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(crudo, dtype=np.int16).astype(float) / 32768


def clave_musica(tipo, info):
    if tipo in ("titulo", "fin"):
        return tipo
    if tipo in ("dif", "dif_revela") or (tipo == "parte" and info == 2):
        return "p2"
    if tipo == "parte":
        return "p1"
    fase = info if tipo == "fase" else info[0]
    return "p1" if fase == 0 else "p1b"


def musica_real(marcas, n):
    """Una canción por bloque, seguida aunque cambie el tramo (si es la misma), con fundidos entre canciones."""
    tramos = []
    for tipo, info, t0, dur in marcas:
        c = clave_musica(tipo, info)
        if tramos and PISTAS[tramos[-1][0]] == PISTAS[c]:
            tramos[-1][2] = t0 + dur
        else:
            tramos.append([c, t0, t0 + dur])
    out, cache = np.zeros(n), {}
    for c, t0, t1 in tramos:
        nombre = PISTAS[c]
        if nombre not in cache:
            cache[nombre] = cargar_mp3(nombre)
        s = cache[nombre]
        i0, i1 = int(t0 * TASA), min(n, int((t1 + 0.5) * TASA))
        trozo = np.tile(s, (i1 - i0) // len(s) + 1)[:i1 - i0].copy()
        fade = int(0.5 * TASA)
        trozo[:fade] *= np.linspace(0, 1, fade)
        trozo[-fade:] *= np.linspace(1, 0, fade)
        out[i0:i1] += trozo
    return out


def render(salida, por_fase, n_dif, semilla):
    partes, niveles, difs, total_niv = guion(por_fase, n_dif, semilla)
    total = sum(p[2] for p in partes)
    n_aud = int((total + 2) * TASA)
    pista = np.zeros(n_aud)

    def poner(son, t):
        son = np.asarray(son, dtype=float)
        i = int(t * TASA)
        k = min(len(son), n_aud - i)
        if k > 0:
            pista[i:i + k] += son[:k]

    marcas, t = [], 0.0
    for tipo, info, dur in partes:
        if tipo in ("parte", "fase"):
            poner(reels.whoosh(0.35, 0.12), t)
        elif tipo == "carta":
            poner(reels.pop(0.08), t)
        elif tipo == "cuenta":
            for s in range(int(dur)):
                poner(retos.tic(s >= dur - 2, 0.07), t + s)
        elif tipo in ("revela", "dif_revela"):
            for k in range(3 if tipo == "dif_revela" else 1):
                poner(reels.ding(0.09), t + k * 0.6)
        marcas.append((tipo, info, t, dur))
        t += dur
    mus = musica_real(marcas, n_aud)
    gan = np.full(n_aud, 0.8)
    for tipo, info, t0, dur in marcas:
        if tipo in ("cuenta", "dif"):
            gan[int(t0 * TASA):int((t0 + dur) * TASA)] = 0.62
    gan = np.convolve(gan, np.ones(int(0.2 * TASA)) / int(0.2 * TASA), mode="same")
    pista += mus * gan

    salida.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wav = f"{tmp}/a.wav"
        reels.guardar_wav(pista.tolist(), wav)
        ff = subprocess.Popen([reels.FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                               "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a",
                               "-af", f"loudnorm=I={reels.LUFS}:TP=-1.5:LRA=11", "-c:v", "libx264", "-preset",
                               "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                               "-ar", "44100", "-t", f"{total:.2f}", "-movflags", "+faststart", str(salida)],
                              stdin=subprocess.PIPE)
        i = 0
        for n in range(int(total * FPS)):
            tg = n / FPS
            while i + 1 < len(marcas) and tg >= marcas[i + 1][2]:
                i += 1
            tipo, info, t0, dur = marcas[i]
            img = frame(tipo, info, tg - t0, dur, niveles, difs, total_niv)
            if tipo in ("parte", "fase", "fin", "dif") and tg - t0 < 0.2:   # fundido corto entre bloques
                img = Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), img, (tg - t0) / 0.2)
            ff.stdin.write(img.convert("RGB").tobytes())
        ff.stdin.close()
        if ff.wait() != 0:
            sys.exit("ffmpeg falló")
    print(f"OK {salida.name}: {total / 60:.1f} min, {total_niv} niveles + {len(difs)} imágenes de diferencias")
    return niveles, difs


def frame(tipo, info, ts, dur, niveles, difs, total_niv):
    if tipo == "titulo":
        img = fondo("titulo")
        # de fondo, una cuadrícula del juego, grande y desenfocada, que se mueve despacio
        rej = niveles[len(niveles) // 2]
        cap = rej.completa.crop((REJ_X, REJ_Y, REJ_X + REJ_W, REJ_Y + REJ_H))
        cap = cap.resize((W + 200, int((W + 200) * REJ_H / REJ_W))).filter(ImageFilter.GaussianBlur(6))
        cap.putalpha(cap.getchannel("A").point(lambda v: v * 0.22))
        img.alpha_composite(cap, (-100 - int(ts * 12), -300 - int(ts * 8)))
        d = ImageDraw.Draw(img, "RGBA")
        e1, e2, e3 = suave(ts / 0.6), suave((ts - 0.5) / 0.6), suave((ts - 1.2) / 0.6)
        texto(d, (W // 2, 230), CANAL, 52, color=(255, 255, 255, int(220 * e1)), sombra=False)
        d.line([W // 2 - 260 * e1, 280, W // 2 + 260 * e1, 280], fill=(*AMARILLO, int(255 * e1)), width=5)
        texto(d, (W // 2, 420 + int(40 * (1 - e1))), "ENCUENTRA EL DISTINTO", 160,
              color=(255, 255, 255, int(255 * e1)))
        texto(d, (W // 2, 590 + int(40 * (1 - e2))), "Y BUSCA LAS DIFERENCIAS", 96,
              color=(*AMARILLO, int(255 * e2)))
        if e3 > 0:
            pastilla(d, W // 2 - 330, 790, f"PARTE 1 · {total_niv} NIVELES", 50, (70, 90, 230), int(255 * e3))
            pastilla(d, W // 2 + 330, 790, f"PARTE 2 · {len(difs)} IMÁGENES", 50, (220, 60, 140), int(255 * e3))
        if ts > 2.6:
            texto(d, (W // 2, 950), "Apunta tus aciertos y compáralos al final", 46,
                  color=(255, 255, 255, int(200 * suave((ts - 2.6) / 0.6))), sombra=False)
        if ts > dur - 0.4:
            img = Image.blend(img, Image.new("RGBA", (W, H), (0, 0, 0, 255)), (ts - (dur - 0.4)) / 0.4)
        return img
    if tipo == "parte":
        img = fondo("titulo" if info == 1 else "azul")
        d = ImageDraw.Draw(img, "RGBA")
        e = suave(ts / 0.5)
        texto(d, (W // 2, 400), f"PARTE {info}", 90, color=(255, 255, 255, int(200 * e)), sombra=False)
        titulo = "ENCUENTRA EL DISTINTO" if info == 1 else "BUSCA LAS 3 DIFERENCIAS"
        texto(d, (W // 2, 540 + int(30 * (1 - e))), titulo, 150, color=(*AMARILLO, int(255 * e)))
        sub = "Un emoji no es como los demás" if info == 1 else f"{SEG_DIF} segundos por imagen"
        texto(d, (W // 2, 700), sub, 54, color=(255, 255, 255, int(220 * e)), sombra=False)
        return img
    if tipo == "fase":
        img = fondo(TONO_FASE[info])
        d = ImageDraw.Draw(img, "RGBA")
        e = suave(ts / 0.4)
        nom, col = FASES[info][:2]
        pastilla(d, W // 2, 500, nom, int(150 * (0.85 + 0.15 * e)), col)
        texto(d, (W // 2, 700), f"{FASES[info][2]} segundos por nivel", 56, color=(255, 255, 255, int(220 * e)),
              sombra=False)
        return img
    if tipo in ("dif", "dif_revela"):
        dif = difs[info]
        img = fondo("azul")
        pintar_diferencias(img, dif, ts if tipo == "dif" else 1.0, ts if tipo == "dif_revela" else None)
        d = ImageDraw.Draw(img, "RGBA")
        texto(d, (W // 2, 72), "BUSCA LAS 3 DIFERENCIAS", 78)
        texto(d, (W // 2, 150), f"{dif.nombre} · IMAGEN {info + 1} DE {len(difs)}", 42,
              color=(255, 255, 255, 200), sombra=False)
        y = PY + PH + 55
        if tipo == "dif":
            quedan = SEG_DIF - ts
            x0, x1 = PX[0], PX[1] + PW
            d.rounded_rectangle([x0, y - 9, x1, y + 9], 9, fill=(255, 255, 255, 45))
            d.rounded_rectangle([x0, y - 9, x0 + (x1 - x0) * max(0.0, quedan / SEG_DIF), y + 9], 9,
                                fill=AMARILLO if quedan <= 3 else BLANCO)
            texto(d, (PX[1] + PW - 10, 72), f"{max(1, math.ceil(quedan))} s", 64,
                  color=AMARILLO if quedan <= 3 else BLANCO, ancla="rm")
        else:
            texto(d, (W // 2, y), "¿LAS ENCONTRASTE TODAS?", 56, color=AMARILLO)
        return img
    if tipo == "fin":
        img = fondo("titulo")
        d = ImageDraw.Draw(img, "RGBA")
        texto(d, (W // 2, 150), "¿CUÁNTOS ACIERTOS HAS TENIDO?", 100, color=AMARILLO)
        maximo = total_niv + 3 * len(difs)
        cortes = [maximo // 4, maximo // 2, (3 * maximo) // 4]
        tramos = [(f"0 - {cortes[0]}", "BUENA VISTA", (90, 110, 160)),
                  (f"{cortes[0] + 1} - {cortes[1]}", "OJO RÁPIDO", (46, 170, 110)),
                  (f"{cortes[1] + 1} - {cortes[2]}", "VISTA DE ÁGUILA", (255, 140, 40)),
                  (f"{cortes[2] + 1} - {maximo}", "GENIO VISUAL", (150, 70, 230))]
        for j, (rango, nombre, col) in enumerate(tramos):
            e = suave((ts - 0.3 - j * 0.35) / 0.4)
            if e <= 0:
                continue
            y, dx = 330 + j * 150, int(80 * (1 - e))
            d.rounded_rectangle([420 + dx, y - 58, W - 420 + dx, y + 58], 30, fill=(*col, int(235 * e)))
            texto(d, (620 + dx, y), rango, 64, color=(255, 255, 255, int(255 * e)), sombra=False)
            texto(d, (1160 + dx, y), nombre, 64, color=(255, 255, 255, int(255 * e)), sombra=False)
        if ts > 2.2:
            texto(d, (W // 2, 960), "Escribe tu puntuación en los comentarios · Suscríbete para el próximo reto", 46,
                  color=(255, 255, 255, int(230 * suave((ts - 2.2) / 0.5))), sombra=False)
        return img

    fase, n = info
    rej = niveles[n - 1]
    img = fondo(TONO_FASE[fase])
    seg = FASES[fase][2]
    if tipo == "carta":
        img.alpha_composite(rej.panel)
        d = ImageDraw.Draw(img, "RGBA")
        e = suave(ts / 0.3)
        texto(d, ((REJ_X * 2 + REJ_W) // 2, H // 2), f"NIVEL {n}", int(170 * (0.85 + 0.15 * e)),
              color=(*FASES[fase][1], int(255 * e)), sombra=False)
        columna(d, n, total_niv, fase)
        return img
    if tipo == "cuenta":
        rej.entrada(img, ts)
        d = ImageDraw.Draw(img, "RGBA")
        columna(d, n, total_niv, fase, seg - ts, seg)
        return img
    img.alpha_composite(rej.revelada)
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = rej.centro(*rej.pos)
    e = suave(ts / 0.35)
    s = rej.dist.resize((int(rej.dist.width * (1 + 0.35 * e)), int(rej.dist.height * (1 + 0.35 * e))))
    r = int(rej.celda * (0.95 - 0.15 * e))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=AMARILLO, width=9)
    img.alpha_composite(s, (cx - s.width // 2, cy - s.height // 2))
    d = ImageDraw.Draw(img, "RGBA")
    columna(d, n, total_niv, fase)
    cxp = (PANEL_X + W) // 2
    texto(d, (cxp, 620), "¡AQUÍ ESTABA!", 76, color=AMARILLO)
    texto(d, (cxp, 720), "¿Lo viste? Suma 1", 48, sombra=False)
    return img


def miniatura(niveles, destino):
    """1280x720: a la izquierda la cuadrícula con el distinto rodeado; a la derecha el texto."""
    rej = niveles[-1]
    img = fondo("titulo")
    img.alpha_composite(rej.completa)
    img = img.resize((1280, 720), Image.LANCZOS)
    k = 1280 / W
    cx, cy = rej.centro(*rej.pos)
    cx, cy = cx * k, cy * k
    d = ImageDraw.Draw(img, "RGBA")
    r = rej.celda * k * 0.95
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(235, 40, 60), width=9)
    d.line([cx + r + 150, cy - r - 110, cx + r + 10, cy - r + 5], fill=(235, 40, 60), width=16)
    d.polygon([(cx + r + 5, cy - r + 10), (cx + r + 60, cy - r - 8), (cx + r + 22, cy - r - 45)], fill=(235, 40, 60))
    d.rectangle([820, 0, 1280, 720], fill=(10, 8, 30, 210))
    texto(d, (1050, 160), "¿LO VES?", 110, color=AMARILLO, borde=6)
    texto(d, (1050, 330), "SOLO EL 1%", 92, borde=6)
    texto(d, (1050, 440), "LLEGA AL", 80, borde=5)
    texto(d, (1050, 545), "FINAL", 110, color=(235, 40, 60), borde=6)
    img.convert("RGB").save(destino, quality=92)


if __name__ == "__main__":
    if "--muestra" in sys.argv:
        niv, difs = render(SALIDA / "muestra.mp4", por_fase=2, n_dif=2, semilla=7)
        miniatura(niv, SALIDA / "muestra_miniatura.jpg")
    else:
        num = int(sys.argv[1]) if len(sys.argv) > 1 else 1
        niv, difs = render(SALIDA / f"largo_{num:02d}.mp4", por_fase=10, n_dif=10, semilla=100 + num)
        miniatura(niv, SALIDA / f"largo_{num:02d}_miniatura.jpg")
