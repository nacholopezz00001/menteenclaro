"""Vídeo largo de YouTube para «Reto en 5» (horizontal 1920x1080): N niveles de «encuentra el distinto»,
del fácil al imposible, en tres fases, con contador, reloj y clasificación final.

    python cuenta2/largo.py --muestra     -> cuenta2/largos/muestra.mp4 (unos 2 min) + miniatura
    python cuenta2/largo.py 1             -> cuenta2/largos/largo_01.mp4 (45 niveles, ~8 min) + miniatura
"""
import math
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import lote
import retos
from retos import AMARILLO, TASA, fuente, sprite
import reels

W, H, FPS = 1920, 1080, 30
SALIDA = retos.BASE / "cuenta2" / "largos"
VOZ = "edge:" + retos.VOZ
CANAL = "RETO EN 5"
# (nombre, color, segundos para buscar, columnas, filas, lista de parejas)
FASES = [("FÁCIL", (46, 196, 110), 6, 10, 7, lote.N1),
         ("DIFÍCIL", (235, 59, 90), 8, 12, 8, lote.N2),
         ("IMPOSIBLE", (140, 30, 200), 10, 14, 9, lote.N3)]
CARTA, REVELA = 0.7, 1.6
ROJO = (235, 59, 90)
REJ_X, REJ_Y, REJ_W, REJ_H = 70, 70, 1080, 940      # zona de la cuadrícula
PANEL_X = 1220                                      # columna derecha


# ---------- dibujo ----------
_degradados = {}


def fondo(t, fase):
    if fase not in _degradados:
        tonos = [((20, 90, 70), (40, 40, 120)), ((120, 20, 60), (60, 20, 120)), ((40, 10, 90), (10, 10, 40))]
        (r1, g1, b1), (r2, g2, b2) = tonos[fase]
        g = Image.new("RGB", (256, 1))
        for x in range(256):
            k = x / 255
            g.putpixel((x, 0), (int(r1 + (r2 - r1) * k), int(g1 + (g2 - g1) * k), int(b1 + (b2 - b1) * k)))
        _degradados[fase] = g.resize((W, H))
    img = _degradados[fase].copy()
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(9):
        x = (i * 233 + 90) % W
        y = (H - (t * 40 + i * 210) % (H + 300)) + 150
        d.ellipse([x - 90, y - 90, x + 90, y + 90], fill=(255, 255, 255, 14))
    return img.convert("RGBA")


def texto(d, xy, s, tam, color="white", borde=6, ancla="mm", max_w=None):
    f = fuente(tam)
    while max_w and d.textlength(s, font=f) > max_w and tam > 30:
        tam -= 4
        f = fuente(tam)
    d.text(xy, s, font=f, fill=color, anchor=ancla, stroke_width=borde, stroke_fill="black")


def pastilla(d, cx, cy, s, tam, color):
    f = fuente(tam)
    w = d.textlength(s, font=f)
    d.rounded_rectangle([cx - w / 2 - 30, cy - tam * 0.72, cx + w / 2 + 30, cy + tam * 0.72], int(tam * 0.7),
                        fill=color, outline="black", width=5)
    d.text((cx, cy), s, font=f, fill="white", anchor="mm", stroke_width=4, stroke_fill="black")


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
        self.panel = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(self.panel).rounded_rectangle(
            [self.x0 - 22, self.y0 - 22, self.x0 + self.celda * cols + 22, self.y0 + self.celda * filas + 22],
            36, fill=(255, 255, 255, 238))
        self.completa = Image.alpha_composite(self.panel, self.capa)
        self.revelada = Image.alpha_composite(self.panel, self.tenue)

    def centro(self, c, f):
        return self.x0 + c * self.celda + self.celda // 2, self.y0 + f * self.celda + self.celda // 2

    def cascada(self, img, ts):
        img.alpha_composite(self.panel)
        for f in range(self.filas):
            e = (ts - f * 0.3 / self.filas) / 0.12
            if e <= 0:
                continue
            e = min(1.0, e)
            y0 = self.y0 + f * self.celda
            tira = self.capa.crop((0, y0 - 10, PANEL_X - 20, y0 + self.celda + 10))
            if e < 1:
                tira.putalpha(tira.getchannel("A").point(lambda v, e=e: int(v * e)))
            img.alpha_composite(tira, (0, y0 - 10 + int(-50 * (1 - e) ** 2)))


def columna(img, d, n_nivel, total, fase, quedan=None, seg=None):
    """Columna derecha: canal, nivel N/total, fase, reloj y barra de progreso."""
    cx = (PANEL_X + W) // 2
    texto(d, (cx, 70), CANAL, 40, color=(240, 240, 240), borde=3)
    texto(d, (cx, 190), f"NIVEL {n_nivel}", 110)
    texto(d, (cx, 280), f"de {total}", 44, color=(220, 220, 220), borde=3)
    nombre, col = FASES[fase][:2]
    pastilla(d, cx, 380, nombre, 56, col)
    if quedan is not None:
        r = 150
        cy = 640
        urgente = quedan <= 2
        color = ROJO if urgente else (255, 255, 255)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(0, 0, 0, 150))
        d.arc([cx - r + 10, cy - r + 10, cx + r - 10, cy + r - 10], -90, -90 + 360 * max(0.0, quedan / seg),
              fill=color, width=22)
        pulso = 1 + 0.7 * max(0.0, (quedan % 1) - 0.75) if urgente else 1
        texto(d, (cx, cy), str(max(1, math.ceil(quedan))), int(170 * pulso), color=color)
    # barra de progreso con las tres fases
    x0, x1, y = PANEL_X + 40, W - 60, 960
    d.rounded_rectangle([x0, y - 14, x1, y + 14], 14, fill=(0, 0, 0, 120))
    hecho = (n_nivel - 1) / total
    d.rounded_rectangle([x0, y - 14, x0 + max(28, (x1 - x0) * hecho), y + 14], 14, fill=AMARILLO)
    for k in (1, 2):
        xk = x0 + (x1 - x0) * k / 3
        d.line([xk, y - 20, xk, y + 20], fill="white", width=4)
    texto(d, (cx, 1015), "APUNTA TUS ACIERTOS", 36, color=(240, 240, 240), borde=3)


# ---------- guion ----------
def guion(por_fase, semilla):
    rnd = random.Random(semilla)
    partes = [("intro", None, 7.5)]
    niveles = []
    for fi, (nombre, col, seg, cols, filas, parejas) in enumerate(FASES):
        elegidas = rnd.sample(range(len(parejas)), por_fase)
        partes.append(("fase", fi, 2.8))
        for k in elegidas:
            b, dd, giro = parejas[k]
            niveles.append(Rejilla(b, dd, giro, cols, filas, rnd.randrange(10 ** 6)))
            n = len(niveles)
            partes += [("carta", (fi, n), CARTA), ("cuenta", (fi, n), seg), ("revela", (fi, n), REVELA)]
    partes.append(("fin", None, 9.0))
    return partes, niveles


VOCES = {
    "intro": "{total} niveles. Del fácil al imposible. Cuenta cuántos encuentras, y al final te digo qué vista "
             "tienes. ¿Preparado?",
    "fase0": "Fase uno. Fácil. Para calentar.",
    "fase1": "Fase dos. Ahora se complica.",
    "fase2": "Fase tres. Imposible. Aquí cae casi todo el mundo.",
    "fin": "¿Cuántos encontraste? Dímelo en los comentarios. Y suscríbete: cada semana, un reto nuevo.",
}


def render(salida, por_fase, semilla):
    partes, niveles = guion(por_fase, semilla)
    total_niv = len(niveles)
    total = sum(p[2] for p in partes)
    voces = {k: np.array(reels.sintetizar(VOZ, v.format(total=total_niv))[0]) for k, v in VOCES.items()}
    n_aud = int((total + 2) * TASA)
    pista = np.zeros(n_aud)

    def poner(son, t):
        son = np.asarray(son, dtype=float)
        i = int(t * TASA)
        k = min(len(son), n_aud - i)
        if k > 0:
            pista[i:i + k] += son[:k]

    marcas, t = [], 0.0
    tramos = []
    for tipo, info, dur in partes:
        if tipo == "intro":
            poner(reels.boom(0.3), t)
            poner(voces["intro"], t + 0.6)
        elif tipo == "fase":
            poner(reels.whoosh(0.3, 0.18), t)
            poner(reels.boom(0.32), t + 0.15)
            poner(voces[f"fase{info}"], t + 0.4)
        elif tipo == "carta":
            poner(reels.pop(0.10), t)
            poner(reels.whoosh(0.2, 0.10), t)
        elif tipo == "cuenta":
            for s in range(int(dur)):
                fin = s >= dur - 2
                poner(retos.tic(fin), t + s)
                if fin:
                    poner(retos.tic(True, 0.08), t + s + 0.5)
            poner(reels.riser(1.2, 0.09), t + dur - 1.2)
        elif tipo == "revela":
            poner(reels.ding(0.10), t)
            poner(reels.boom(0.16), t)
        elif tipo == "fin":
            poner(reels.boom(0.25), t)
            poner(voces["fin"], t + 0.5)
        tramos.append(({"intro": "carta", "fase": "carta"}.get(tipo, tipo), t, dur))
        marcas.append((tipo, info, t, dur))
        t += dur
    base = np.array(retos.musica2(total + 1, tramos))
    k = min(len(base), n_aud)
    pista[:k] += base[:k] * 0.75

    salida.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wav = f"{tmp}/a.wav"
        reels.guardar_wav(pista.tolist(), wav)
        ff = subprocess.Popen([reels.FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                               "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a",
                               "-af", f"loudnorm=I={reels.LUFS}:TP=-1.5:LRA=11", "-c:v", "libx264", "-preset",
                               "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                               "-ar", "44100", "-t", f"{total:.2f}", "-movflags", "+faststart", str(salida)],
                              stdin=subprocess.PIPE)
        i = 0
        for n in range(int(total * FPS)):
            tg = n / FPS
            while i + 1 < len(marcas) and tg >= marcas[i + 1][2]:
                i += 1
            tipo, info, t0, dur = marcas[i]
            ts = tg - t0
            img = frame(tipo, info, ts, dur, tg, niveles, total_niv)
            ff.stdin.write(img.convert("RGB").tobytes())
        ff.stdin.close()
        if ff.wait() != 0:
            sys.exit("ffmpeg falló")
    print(f"OK {salida.name}: {total / 60:.1f} min, {total_niv} niveles")
    return niveles


def frame(tipo, info, ts, dur, tg, niveles, total_niv):
    if tipo == "intro":
        img = fondo(tg, 0)
        d = ImageDraw.Draw(img, "RGBA")
        e = min(1.0, ts / 0.35)
        texto(d, (W // 2, 200), CANAL, 60, color=(240, 240, 240), borde=4)
        texto(d, (W // 2, 400), "ENCUENTRA EL DISTINTO", int(150 * (0.8 + 0.2 * e)), borde=10)
        texto(d, (W // 2, 580), f"{total_niv} NIVELES: DEL FÁCIL AL IMPOSIBLE", 90, color=AMARILLO, borde=8)
        if ts > 2.0:
            for j, (nom, col) in enumerate((f[0], f[1]) for f in FASES):
                if ts > 2.0 + j * 0.4:
                    pastilla(d, W // 2 + (j - 1) * 480, 790, nom, 70, col)
        if ts > 4.0:
            texto(d, (W // 2, 960), "SOLO EL 1% LLEGA AL FINAL", 64, borde=6)
        return img
    if tipo == "fase":
        img = fondo(tg, info)
        d = ImageDraw.Draw(img, "RGBA")
        e = min(1.0, ts / 0.25)
        nom, col = FASES[info][:2]
        texto(d, (W // 2, 380), f"FASE {info + 1}", int(130 * (0.7 + 0.3 * e)), borde=8)
        pastilla(d, W // 2, 600, nom, int(150 * (0.7 + 0.3 * e)), col)
        texto(d, (W // 2, 820), f"{FASES[info][2]} SEGUNDOS POR NIVEL", 60, color=AMARILLO, borde=5)
        return img
    if tipo == "fin":
        img = fondo(tg, 2)
        d = ImageDraw.Draw(img, "RGBA")
        texto(d, (W // 2, 120), "¿CUÁNTOS ENCONTRASTE?", 110, color=AMARILLO, borde=8)
        tramos = [(f"0 - {total_niv // 3}", "VISTA NORMAL", "😅", (120, 120, 140)),
                  (f"{total_niv // 3 + 1} - {2 * total_niv // 3}", "VISTA RÁPIDA", "😎", (46, 196, 110)),
                  (f"{2 * total_niv // 3 + 1} - {total_niv - 1}", "VISTA DE ÁGUILA", "🦅", (235, 59, 90)),
                  (f"{total_niv}", "¿ERES HUMANO?", "🤖", (140, 30, 200))]
        for j, (rango, nombre, em, col) in enumerate(tramos):
            if ts < 0.4 + j * 0.5:
                continue
            y = 300 + j * 165
            d.rounded_rectangle([360, y - 65, W - 360, y + 65], 40, fill=(*col, 230), outline="black", width=5)
            texto(d, (560, y), rango, 70, ancla="mm")
            texto(d, (1060, y), nombre, 70)
            img.alpha_composite(sprite(em, 100), (W - 520, y - 50))
            d = ImageDraw.Draw(img, "RGBA")
        if ts > 3.0:
            texto(d, (W // 2, 990), "COMENTA TU NÚMERO Y SUSCRÍBETE", 60, borde=5)
        return img

    fase, n = info
    rej = niveles[n - 1]
    img = fondo(tg, fase)
    seg = FASES[fase][2]
    if tipo == "carta":
        d = ImageDraw.Draw(img, "RGBA")
        e = min(1.0, ts / 0.2)
        img.alpha_composite(rej.panel)
        d = ImageDraw.Draw(img, "RGBA")
        texto(d, ((REJ_X * 2 + REJ_W) // 2, H // 2), f"NIVEL {n}", int(200 * (1.6 - 0.6 * e)), color=FASES[fase][1],
              borde=10)
        columna(img, d, n, total_niv, fase)
        return img
    if tipo == "cuenta":
        rej.cascada(img, ts)
        d = ImageDraw.Draw(img, "RGBA")
        quedan = seg - ts
        columna(img, d, n, total_niv, fase, quedan, seg)
        if quedan < 1.5:
            a = int(110 * (0.5 + 0.5 * math.sin(ts * 18)))
            for k in range(5):
                d.rectangle([k * 7, k * 7, W - k * 7, H - k * 7], outline=(235, 30, 60, a // (k + 1)), width=7)
        return img
    # revela
    img.alpha_composite(rej.revelada)
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = rej.centro(*rej.pos)
    pulso = 1 + 0.25 * math.sin(min(1.0, ts / 0.3) * math.pi / 2) + 0.05 * math.sin(ts * 12)
    s = rej.dist.resize((int(rej.dist.width * pulso * 1.35), int(rej.dist.height * pulso * 1.35)))
    r = int(rej.celda * 0.8 * pulso)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=AMARILLO, width=10)
    img.alpha_composite(s, (cx - s.width // 2, cy - s.height // 2))
    d = ImageDraw.Draw(img, "RGBA")
    columna(img, d, n, total_niv, fase)
    cxp = (PANEL_X + W) // 2
    texto(d, (cxp, 600), "¡AQUÍ ESTABA!", 80, color=AMARILLO, borde=6)
    texto(d, (cxp, 720), "¿LO VISTE? +1", 64, borde=5)
    if ts < 0.1:
        img = Image.blend(img, Image.new("RGBA", (W, H), (255, 255, 255, 255)), 0.3)
    return img


def miniatura(niveles, destino):
    """1280x720: cuadrícula con el distinto rodeado en rojo + texto grande."""
    rej = niveles[-1]
    img = fondo(0.0, 2)
    img.alpha_composite(rej.completa)
    img = img.resize((1280, 720), Image.LANCZOS)
    k = 1280 / W
    cx, cy = rej.centro(*rej.pos)
    cx, cy = cx * k, cy * k
    d = ImageDraw.Draw(img, "RGBA")
    r = rej.celda * k * 0.95
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=ROJO, width=9)
    # flecha roja hacia el distinto
    d.line([cx + r + 150, cy - r - 110, cx + r + 10, cy - r + 5], fill=ROJO, width=16)
    d.polygon([(cx + r + 5, cy - r + 10), (cx + r + 60, cy - r - 8), (cx + r + 22, cy - r - 45)], fill=ROJO)
    # columna de texto a la derecha
    d.rectangle([820, 0, 1280, 720], fill=(0, 0, 0, 170))
    texto(d, (1050, 150), "¿LO VES?", 110, color=AMARILLO, borde=8)
    texto(d, (1050, 330), "SOLO EL 1%", 92, borde=8)
    texto(d, (1050, 440), "LLEGA AL", 80, borde=7)
    texto(d, (1050, 540), f"NIVEL {len(niveles)}", 100, color=ROJO, borde=8)
    img.convert("RGB").save(destino, quality=92)


if __name__ == "__main__":
    if "--muestra" in sys.argv:
        niv = render(SALIDA / "muestra.mp4", por_fase=4, semilla=7)
        miniatura(niv, SALIDA / "muestra_miniatura.jpg")
    else:
        num = int(sys.argv[1]) if len(sys.argv) > 1 else 1
        niv = render(SALIDA / f"largo_{num:02d}.mp4", por_fase=15, semilla=100 + num)
        miniatura(niv, SALIDA / f"largo_{num:02d}_miniatura.jpg")
