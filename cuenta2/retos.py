"""Cuenta 2 («Reto en 5»): reels de «encuentra el diferente» en 3 niveles, 5 segundos cada uno.

Todo se genera aquí: cuadrícula de emojis (Noto Color Emoji, licencia OFL), cuenta atrás con tic-tac,
revelación con campanita, música sintetizada y voz de edge-tts (la misma que la cuenta 1).

    python cuenta2/retos.py            -> muestras/reto_01.mp4 (primer reto de RETOS)
"""
import math
import random
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import reels  # noqa: E402  (voz, efectos y ffmpeg de la cuenta 1)

BASE = Path(__file__).resolve().parent.parent
W, H, FPS, TASA = 1080, 1920, 30, reels.TASA
ANTON = str(BASE / "fuentes" / "Anton-Regular.ttf")
EMOJI = str(BASE / "fuentes" / "NotoColorEmoji.ttf")
USUARIO = "@reto_en5"
VOZ = "es-MX-JorgeNeural"
SEGUNDOS = 5
AMARILLO = (255, 214, 10)
NIVELES = [("DIFÍCIL", (255, 159, 28)), ("MUY DIFÍCIL", (235, 59, 90)), ("IMPOSIBLE", (140, 30, 200))]

RETOS = [{
    "id": "01",
    "tema": "Navidad",
    "intro": "¿Llegas al nivel tres?",
    "niveles": [
        {"base": "🎄", "distinto": "🌲", "voz": "Nivel uno. Encuentra el árbol diferente.", "cols": 6, "filas": 8},
        {"base": "🎅", "distinto": "🤶", "voz": "Nivel dos. Encuentra a la señora Claus.", "cols": 7, "filas": 9},
        {"base": "😃", "distinto": "😄", "voz": "Nivel tres. Solo los más rápidos. La cara diferente.", "cols": 8, "filas": 10},
    ],
    "cierre": "¿Cuántos encontraste? Comenta uno, dos o tres. Mañana, otro reto.",
}, {
    # versión difícil: la cuadrícula sale justo en el «¡Ya!», la voz no dice qué buscar,
    # más emojis, más pequeños, girados al azar (menos el reloj: girarlo cambiaría la hora) y parejas casi iguales
    "id": "02",
    "tema": "Nochevieja",
    "intro": "Casi nadie pasa del nivel dos. Cinco segundos por nivel.",
    "niveles": [
        {"base": "⭐", "distinto": "🌟", "voz": "Nivel uno. ¿Listo? ¡Ya!", "cols": 7, "filas": 10, "giro": 14},
        {"base": "😀", "distinto": "😃", "voz": "Nivel dos. ¡Ya!", "cols": 8, "filas": 11, "giro": 10},
        {"base": "🕛", "distinto": "🕚", "voz": "Nivel tres. El imposible. ¡Ya!", "cols": 9, "filas": 12, "giro": 0},
    ],
    "cierre": "¿Cuántos encontraste? Comenta uno, dos o tres. Mañana, otro reto.",
    "dificil": True,
}, {
    # versión rápida: sin intro. Segundo 0: cartel «NIVEL 1» de golpe; 0,6 s: cae la cuadrícula y corre el
    # reloj; la voz dice el gancho mientras ya buscas. Orden por dificultad real (probado): reloj < estrella < cara
    # (una aguja inclinada entre rectas salta a la vista sola; las caras son las que de verdad cuestan)
    "id": "03",
    "tema": "Nochevieja",
    "rapido": True,
    "gancho": "CASI NADIE PASA DEL NIVEL 2",
    "niveles": [
        {"base": "🕛", "distinto": "🕚", "voz": "¡Casi nadie pasa del nivel dos!", "cols": 8, "filas": 11, "giro": 0},
        {"base": "⭐", "distinto": "🌟", "voz": "Nivel dos.", "cols": 8, "filas": 11, "giro": 14},
        {"base": "😀", "distinto": "😃", "voz": "Último nivel.", "cols": 9, "filas": 12, "giro": 10},
    ],
    "cierre": "¿Cuántos encontraste? Comenta uno, dos o tres.",
}, {
    # como el 03, pero con un arranque menos brusco (el cartel entra más suave y dura lo que tarda la voz)
    # y otro gancho: «¿Tienes vista de águila?» (reta sin inventar estadísticas). La cuadrícula cae en el «¡Ya!»
    "id": "04",
    "tema": "Nochevieja",
    "rapido": True,
    "gancho": "¿TIENES VISTA DE ÁGUILA?",
    "gancho_emoji": "🦅",
    "texto_cuenta": "ENCUENTRA EL DISTINTO",
    "suave": True,
    "musica": 2,
    "niveles": [
        {"base": "🕛", "distinto": "🕚", "voz": "¿Tienes vista de águila? ¡Ya!", "cols": 8, "filas": 11, "giro": 0},
        {"base": "⭐", "distinto": "🌟", "voz": "Nivel dos. ¡Ya!", "cols": 8, "filas": 11, "giro": 14},
        {"base": "😀", "distinto": "😃", "voz": "Último nivel. ¡Ya!", "cols": 9, "filas": 12, "giro": 10},
    ],
    "cierre": "¿Cuántos encontraste? Comenta uno, dos o tres.",
}]


# ---------- dibujo ----------
def fuente(tam):
    return ImageFont.truetype(ANTON, tam)


_sprites = {}


def sprite(e, lado):
    """Emoji en color, a `lado` píxeles (Noto solo tiene un tamaño de mapa de bits: 109)."""
    if (e, lado) not in _sprites:
        f = ImageFont.truetype(EMOJI, 109)
        img = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(img).text((80, 80), e, font=f, embedded_color=True, anchor="mm")
        img = img.crop(img.getbbox())
        k = lado / max(img.size)
        _sprites[(e, lado)] = img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))), Image.LANCZOS)
    return _sprites[(e, lado)]


def fondo(t, nivel):
    """Degradado vivo (morado-rosa) que respira despacio; cambia de tono con el nivel."""
    tonos = [((88, 24, 168), (255, 64, 129)), ((32, 46, 190), (0, 200, 220)), ((150, 20, 60), (255, 120, 40)),
             ((40, 20, 110), (180, 60, 230))]
    (r1, g1, b1), (r2, g2, b2) = tonos[nivel]
    img = Image.new("RGB", (1, 256))
    for y in range(256):
        k = y / 255
        img.putpixel((0, y), (int(r1 + (r2 - r1) * k), int(g1 + (g2 - g1) * k), int(b1 + (b2 - b1) * k)))
    img = img.resize((W, H))
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(7):   # burbujas suaves que suben
        x = (i * 173 + 90) % W
        y = (H - (t * 60 + i * 290) % (H + 300)) + 150
        d.ellipse([x - 120, y - 120, x + 120, y + 120], fill=(255, 255, 255, 18))
    return img


def texto_c(d, y, s, tam, color="white", borde=8):
    f = fuente(tam)
    while d.textlength(s, font=f) > W - 100 and tam > 40:
        tam -= 4
        f = fuente(tam)
    d.text(((W - d.textlength(s, font=f)) / 2, y), s, font=f, fill=color, stroke_width=borde, stroke_fill="black")


def cabecera(d, nivel_txt=None, color=None):
    f = ImageFont.truetype(str(BASE / "fuentes" / "Anton-Regular.ttf"), 38)
    d.text(((W - d.textlength(USUARIO, font=f)) / 2, 150), USUARIO, font=f, fill="#F2F2F2", stroke_width=3,
           stroke_fill="black")
    if nivel_txt:
        f2 = fuente(64)
        w = d.textlength(nivel_txt, font=f2)
        d.rounded_rectangle([(W - w) / 2 - 36, 215, (W + w) / 2 + 36, 305], 45, fill=color, outline="black", width=5)
        d.text(((W - w) / 2, 222), nivel_txt, font=f2, fill="white", stroke_width=4, stroke_fill="black")


class Cuadricula:
    def __init__(self, nv, semilla):
        self.cols, self.filas = nv["cols"], nv["filas"]
        self.celda = min(900 // self.cols, 1060 // self.filas)
        self.x0 = (W - self.celda * self.cols) // 2
        self.y0 = 420 + (1060 - self.celda * self.filas) // 2
        rnd = random.Random(semilla)
        # el distinto nunca en el borde: así no se encuentra solo mirando las esquinas
        self.pos = (rnd.randrange(1, self.cols - 1), rnd.randrange(1, self.filas - 1))
        lado = int(self.celda * 0.84)
        self.base, self.dist = sprite(nv["base"], lado), sprite(nv["distinto"], lado)
        giro = nv.get("giro", 0)
        self.giros = {(c, f): rnd.uniform(-giro, giro) for c in range(self.cols) for f in range(self.filas)}
        self.capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.capa_tenue = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        tenue = self.base.copy()
        tenue.putalpha(tenue.getchannel("A").point(lambda v: v * 0.22))
        for c in range(self.cols):
            for f in range(self.filas):
                cx, cy = self.centro(c, f)
                s = self.dist if (c, f) == self.pos else self.base
                if self.giros[(c, f)]:
                    s = s.rotate(self.giros[(c, f)], resample=Image.BICUBIC, expand=True)
                self.capa.alpha_composite(s, (cx - s.width // 2, cy - s.height // 2))
                if (c, f) != self.pos:
                    self.capa_tenue.alpha_composite(tenue, (cx - tenue.width // 2, cy - tenue.height // 2))
        # panel translúcido detrás de la cuadrícula
        self.panel = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(self.panel).rounded_rectangle(
            [self.x0 - 24, self.y0 - 24, self.x0 + self.celda * self.cols + 24, self.y0 + self.celda * self.filas + 24],
            40, fill=(255, 255, 255, 235))
        # versión borrosa: se ve que hay algo, pero no se puede buscar todavía
        self.borrosa = Image.alpha_composite(self.panel, self.capa).filter(ImageFilter.GaussianBlur(22))

    def centro(self, c, f):
        return self.x0 + c * self.celda + self.celda // 2, self.y0 + f * self.celda + self.celda // 2

    def entrada(self, img, k):
        """Aparece con un pequeño zoom en los primeros fotogramas."""
        e = min(1.0, k / 6)
        esc = 0.85 + 0.15 * (1 - (1 - e) ** 3)
        capa = Image.alpha_composite(self.panel, self.capa)
        if esc < 1:
            cw, ch = int(W * esc), int(H * esc)
            capa = capa.resize((cw, ch))
            lienzo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            lienzo.alpha_composite(capa, ((W - cw) // 2, (int(H * 0.5) - int(ch * 0.5))))
            capa = lienzo
            capa.putalpha(capa.getchannel("A").point(lambda v: int(v * e)))
        img.alpha_composite(capa)


def reloj(d, quedan, total):
    """Cuenta atrás: número grande en un círculo y barra que se vacía (roja al final)."""
    cx, cy, r = W // 2, 1640, 95
    urgente = quedan <= 2
    color = (235, 59, 90) if urgente else (255, 255, 255)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(0, 0, 0, 150))
    frac = max(0.0, quedan / total)
    d.arc([cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8], -90, -90 + 360 * frac, fill=color, width=16)
    n = str(max(1, math.ceil(quedan)))
    f = fuente(120)
    pulso = 1 + 0.18 * max(0.0, (quedan % 1) - 0.75) * 4 if urgente else 1
    f = fuente(int(120 * pulso))
    d.text((cx, cy), n, font=f, fill=color, anchor="mm", stroke_width=5, stroke_fill="black")


# ---------- sonido ----------
def tic(alto=False, vol=0.11):
    n = int(TASA * 0.045)
    fr = 2400 if alto else 1600
    return [vol * math.sin(2 * math.pi * fr * i / TASA) * (1 - i / n) ** 4 for i in range(n)]


def musica(dur, bpm=124):
    """Base sencilla y original: bombo, charles y un bajo de dos notas. Muy baja, debajo de la voz."""
    out = [0.0] * int(dur * TASA)
    paso = 60 / bpm
    rnd = random.Random(5)
    notas = [55.0, 55.0, 65.41, 49.0]
    b = 0
    t = 0.0
    while t < dur:
        i0 = int(t * TASA)
        for k in range(int(TASA * 0.25)):          # bombo
            if i0 + k < len(out):
                out[i0 + k] += 0.30 * math.sin(2 * math.pi * (45 + 90 * math.exp(-k / 600)) * k / TASA) * math.exp(-k / 2600)
        h0 = int((t + paso / 2) * TASA)            # charles a contratiempo
        for k in range(int(TASA * 0.04)):
            if h0 + k < len(out):
                out[h0 + k] += 0.05 * rnd.uniform(-1, 1) * (1 - k / (TASA * 0.04))
        f = notas[(b // 4) % 4] * 2                # bajo
        for k in range(int(TASA * paso * 0.9)):
            if i0 + k < len(out):
                out[i0 + k] += 0.07 * math.sin(2 * math.pi * f * k / TASA) * math.exp(-k / (TASA * 0.35))
        b += 1
        t += paso
    return out


# ---------- montaje ----------
def render(reto, salida):
    voz = "edge:" + VOZ
    partes = []   # (tipo, datos, duración)
    for i, nv in enumerate(reto["niveles"]):
        texto = (reto["intro"] + " " + nv["voz"]) if i == 0 else nv["voz"]
        m, _ = reels.sintetizar(voz, texto)
        partes.append(("voz", (i, m), len(m) / TASA + 0.1))
        partes.append(("cuenta", i, SEGUNDOS))
        partes.append(("revela", i, 1.3))
    m_fin, _ = reels.sintetizar(voz, reto["cierre"])
    partes.append(("fin", m_fin, len(m_fin) / TASA + 0.8))
    total = sum(p[2] for p in partes)

    pista = [0.0] * int(total * TASA + TASA)
    base = musica(total + 1)
    for k, s in enumerate(base):
        pista[k] += s * 1.1   # la música rellena las cuentas atrás (sin voz): así el volumen final llega a -14
    t = 0.0
    marcas = []
    for tipo, datos, dur in partes:
        if tipo in ("voz", "fin"):
            m = datos[1] if tipo == "voz" else datos
            reels.mezclar(pista, [s * 1.0 for s in m], t)
            if tipo == "voz" and datos[0] > 0:
                reels.mezclar(pista, reels.whoosh(0.3, 0.14), max(0, t - 0.28))
        elif tipo == "cuenta":
            for s in range(SEGUNDOS):
                reels.mezclar(pista, tic(s >= SEGUNDOS - 2), t + s)
                if s >= SEGUNDOS - 2:   # los dos últimos segundos, doble tic: más tensión
                    reels.mezclar(pista, tic(True, 0.08), t + s + 0.5)
            reels.mezclar(pista, reels.riser(1.2, 0.10), t + SEGUNDOS - 1.2)
        elif tipo == "revela":
            reels.mezclar(pista, reels.ding(0.10), t)
            reels.mezclar(pista, reels.boom(0.18), t)
        marcas.append((tipo, datos, t, dur))
        t += dur

    cuadriculas = [Cuadricula(nv, 100 + i) for i, nv in enumerate(reto["niveles"])]
    with tempfile.TemporaryDirectory() as tmp:
        wav = f"{tmp}/a.wav"
        reels.guardar_wav(pista, wav)
        ff = subprocess.Popen([reels.FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                               "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a",
                               "-af", f"loudnorm=I={reels.LUFS}:TP=-1.5:LRA=11", "-c:v", "libx264", "-preset",
                               "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                               "-ar", "44100", "-t", f"{total:.2f}", "-movflags", "+faststart", str(salida)],
                              stdin=subprocess.PIPE)
        n_total = int(total * FPS)
        for n in range(n_total):
            tg = n / FPS
            tipo, datos, t0, dur = next(m for m in marcas if m[2] <= tg < m[2] + m[3] or m is marcas[-1])
            ts = tg - t0
            if tipo == "fin":
                img = fondo(tg, 3).convert("RGBA")
            else:
                nivel = datos[0] if tipo == "voz" else datos
                img = fondo(tg, nivel).convert("RGBA")
                cu = cuadriculas[nivel]
                # la cuadrícula entra al empezar la voz del nivel
                k_ini = int(round((t0 if tipo == "voz" else
                                   next(m[2] for m in marcas if m[0] == "voz" and m[1][0] == nivel)) * FPS))
                if tipo == "revela":
                    img.alpha_composite(cu.panel)
                    img.alpha_composite(cu.capa_tenue)
                elif tipo == "voz" and reto.get("dificil"):
                    img.alpha_composite(cu.borrosa)          # aún no se puede buscar
                elif tipo == "cuenta" and reto.get("dificil"):
                    cu.entrada(img, int(round(ts * FPS)))  # aparece justo en el «¡Ya!»
                else:
                    cu.entrada(img, n - k_ini)
            d = ImageDraw.Draw(img, "RGBA")
            if tipo == "fin":
                cabecera(d)
                e = min(1.0, ts / 0.25)
                texto_c(d, 520, "¿CUÁNTOS", int(150 * (0.8 + 0.2 * e)))
                texto_c(d, 690, "ENCONTRASTE?", int(150 * (0.8 + 0.2 * e)), color=AMARILLO)
                for j, (nom, col) in enumerate(NIVELES):   # tres botones: 1, 2, 3
                    x = W // 2 + (j - 1) * 260
                    sal = min(1.0, max(0.0, (ts - 0.3 - j * 0.2) / 0.2))
                    if sal > 0:
                        r = int(100 * (0.6 + 0.4 * sal))
                        d.ellipse([x - r, 1060 - r, x + r, 1060 + r], fill=col, outline="black", width=6)
                        d.text((x, 1060), str(j + 1), font=fuente(int(130 * sal) + 1), fill="white", anchor="mm",
                               stroke_width=5, stroke_fill="black")
                texto_c(d, 1230, "COMENTA TU NÚMERO", 90)
                flecha = sprite("👇", 120)
                img.alpha_composite(flecha, (W // 2 - 60, 1360 + int(12 * math.sin(ts * 8))))
                texto_c(d, 1540, "SIGUE PARA EL RETO DE MAÑANA", 60, color=AMARILLO, borde=5)
            else:
                nombre, col = NIVELES[nivel]
                cabecera(d, f"NIVEL {nivel + 1} · {nombre}", col)
                if tipo == "voz" and reto.get("dificil"):
                    # tarjeta sobre la cuadrícula borrosa
                    if nivel == 0 and ts < dur - 1.0:
                        texto_c(d, 760, "CASI NADIE PASA", 120)
                        texto_c(d, 910, "DEL NIVEL 2", 140, color=AMARILLO)
                        texto_c(d, 1100, "5 SEGUNDOS POR NIVEL", 70)
                    else:
                        e = min(1.0, (ts - max(0.0, dur - 1.0 if nivel == 0 else 0.0)) / 0.2)
                        texto_c(d, 780, f"NIVEL {nivel + 1}", int(200 * (0.7 + 0.3 * e)))
                        texto_c(d, 1010, "PREPÁRATE…", 90, color=AMARILLO)
                    texto_c(d, 320, "ENCUENTRA EL DISTINTO", 76)
                elif tipo == "voz" and nivel == 0 and ts < 1.6:
                    texto_c(d, 320, "¿LLEGAS AL NIVEL 3?", 84, color=AMARILLO)
                else:
                    texto_c(d, 320, "ENCUENTRA EL DISTINTO", 76)
                if tipo == "cuenta":
                    reloj(d, SEGUNDOS - ts, SEGUNDOS)
                elif tipo == "voz":
                    reloj(d, SEGUNDOS, SEGUNDOS)
                else:   # revelación: el distinto crece, con aro amarillo y «¡AQUÍ!»
                    cx, cy = cu.centro(*cu.pos)
                    pulso = 1 + 0.25 * math.sin(min(1.0, ts / 0.35) * math.pi / 2) + 0.05 * math.sin(ts * 12)
                    s = cu.dist.resize((int(cu.dist.width * pulso * 1.25), int(cu.dist.height * pulso * 1.25)))
                    r = int(cu.celda * 0.75 * pulso)
                    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=AMARILLO, width=12)
                    img.alpha_composite(s, (cx - s.width // 2, cy - s.height // 2))
                    d = ImageDraw.Draw(img, "RGBA")
                    texto_c(d, 1560, "¡AQUÍ ESTABA!", 110, color=AMARILLO)
                    if ts < 0.12:   # destello
                        img = Image.blend(img, Image.new("RGBA", (W, H), (255, 255, 255, 255)), 0.35)
                        d = ImageDraw.Draw(img, "RGBA")
            # barra de progreso arriba
            d.rectangle([0, 0, int(W * n / n_total), 12], fill=AMARILLO)
            ff.stdin.write(img.convert("RGB").tobytes())
        ff.stdin.close()
        if ff.wait() != 0:
            sys.exit("ffmpeg falló")
    print(f"OK {salida.name}: {total:.1f} s")


# ---------- versión rápida (más gancho en los primeros segundos) ----------
CARTA, REVELA = 0.6, 1.0


def entrada_cascada(img, cu, ts):
    """La cuadrícula cae fila a fila en 0,3 s (cada fila con un pequeño rebote)."""
    img.alpha_composite(cu.panel)
    filas = cu.filas
    for f in range(filas):
        e = (ts - f * 0.3 / filas) / 0.12
        if e <= 0:
            continue
        e = min(1.0, e)
        dy = int(-60 * (1 - e) ** 2)
        y0 = cu.y0 + f * cu.celda
        tira = cu.capa.crop((0, y0 - 12, W, y0 + cu.celda + 12))
        if e < 1:
            tira.putalpha(tira.getchannel("A").point(lambda v, e=e: int(v * e)))
        img.alpha_composite(tira, (0, y0 - 12 + dy))


def carta(img, d, nivel, ts, suave=False):
    """«NIVEL N» que entra de golpe (de muy grande a su tamaño) con temblor; `suave`: entrada más tranquila."""
    nombre, col = NIVELES[nivel]
    dur_e, desde = (0.32, 1.5) if suave else (0.18, 2.6)
    e = min(1.0, ts / dur_e)
    esc = desde - (desde - 1) * (1 - (1 - e) ** 3)
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dc = ImageDraw.Draw(capa)
    texto_c(dc, 700, f"NIVEL {nivel + 1}", 230)
    f = fuente(90)
    w = dc.textlength(nombre, font=f)
    dc.rounded_rectangle([(W - w) / 2 - 40, 990, (W + w) / 2 + 40, 1110], 55, fill=col, outline="black", width=6)
    dc.text(((W - w) / 2, 995), nombre, font=f, fill="white", stroke_width=5, stroke_fill="black")
    if esc != 1:
        cw, ch = int(W * esc), int(H * esc)
        capa = capa.resize((cw, ch)).crop(((cw - W) // 2, (ch - H) // 2, (cw - W) // 2 + W, (ch - H) // 2 + H))
    temblor = int((6 if suave else 18) * max(0.0, 1 - (ts - dur_e) / 0.25)) if ts > dur_e else 0
    img.alpha_composite(capa, (random.randint(-temblor, temblor) if temblor else 0, 0))



def musica2(total, tramos, bpm=128):
    """Base más movida y original (La menor, Am-F-C-G), generada aquí, sin derechos de nadie.
    Fuerte en la intro, las revelaciones y el final; durante la búsqueda se queda el ritmo y baja lo demás
    (sin la melodía rápida) para no distraer del tic-tac; redoble en el último segundo y medio de cada cuenta.
    tramos: [(tipo, t0, dur)] con tipo carta / cuenta / revela / fin."""
    import numpy as np
    n = int(total * TASA) + TASA
    t = np.arange(n) / TASA
    beat = 60 / bpm
    sem = beat / 4                                      # semicorchea
    rng = np.random.default_rng(4)
    acordes = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]   # Am F C G (MIDI)
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    kick, clap, hats, bajo, arp, pad, redoble = (np.zeros(n) for _ in range(7))

    def poner(dest, ini, sonido):
        i = int(ini * TASA)
        if i >= n:
            return
        k = min(len(sonido), n - i)
        dest[i:i + k] += sonido[:k]

    tk = np.arange(int(0.22 * TASA)) / TASA
    s_kick = np.sin(2 * np.pi * (48 * tk + 110 * (1 - np.exp(-tk / 0.03)) * 0.03)) * np.exp(-tk / 0.09)
    s_kick = np.sin(2 * np.pi * np.cumsum(45 + 120 * np.exp(-tk / 0.025)) / TASA) * np.exp(-tk / 0.1)
    tc = np.arange(int(0.18 * TASA)) / TASA
    ruido = rng.uniform(-1, 1, len(tc))
    s_clap = (ruido - np.concatenate([[0], ruido[:-1]])) * np.exp(-tc / 0.05) * 0.5
    th = np.arange(int(0.035 * TASA)) / TASA
    r2 = rng.uniform(-1, 1, len(th))
    s_hat = (r2 - np.concatenate([[0], r2[:-1]])) * np.exp(-th / 0.01) * 0.35

    n_sem = int(total / sem) + 2
    for k in range(n_sem):
        ini = k * sem
        compas = int(ini / (beat * 4))
        notas = acordes[compas % 4]
        if k % 4 == 0:
            poner(kick, ini, s_kick)
        if k % 8 == 4:
            poner(clap, ini, s_clap)
        poner(hats, ini, s_hat * (1.0 if k % 2 else 0.55))
        if k % 2 == 0:                                  # bajo en corcheas, con el «hueco» del bombo
            tb = np.arange(int(sem * 2 * TASA)) / TASA
            f = hz(notas[0] - 24)
            env = np.minimum(1, tb / 0.004) * np.exp(-tb / 0.18) * (0.55 if k % 4 == 0 else 1.0)
            poner(bajo, ini, (np.sign(np.sin(2 * np.pi * f * tb)) * 0.35 + np.sin(2 * np.pi * f * tb)) * env * 0.5)
        ta = np.arange(int(sem * 1.6 * TASA)) / TASA      # arpegio rápido (pluck)
        m = notas[k % 3] + 12 + (12 if (k // 3) % 2 else 0)
        f = hz(m)
        sierra = 2 * ((f * ta) % 1) - 1
        poner(arp, ini, (0.6 * sierra + 0.4 * np.sin(2 * np.pi * f * ta)) * np.exp(-ta / 0.07) * 0.35)
    for c in range(int(total / (beat * 4)) + 2):        # colchón de acordes
        ini = c * beat * 4
        tp = np.arange(int(beat * 4 * TASA)) / TASA
        env = np.minimum(1, tp / 0.08) * np.minimum(1, (beat * 4 - tp) / 0.1)
        s = sum(np.sin(2 * np.pi * hz(m) * tp) + 0.3 * np.sin(2 * np.pi * hz(m) * 2 * tp) for m in acordes[c % 4])
        poner(pad, ini, s * env * 0.06)

    # envolventes por tramo: (ritmo, bajo, arpegio, colchón)
    g = {k: np.zeros(n) for k in ("r", "b", "a", "p")}
    for tipo, t0, dur in tramos:
        i0, i1 = int(t0 * TASA), min(n, int((t0 + dur) * TASA))
        nivel = {"carta": (1, 1, 1, 1), "revela": (1, 1, 1, 1), "fin": (1, 1, 0.8, 1),
                 "cuenta": (0.85, 0.8, 0.0, 0.5)}[tipo]
        for (k, v) in zip(("r", "b", "a", "p"), nivel):
            g[k][i0:i1] = v
        if tipo == "cuenta":                            # redoble que acelera hasta la revelación
            ini = t0 + dur - 1.5
            k = 0
            while ini + k * 0.0625 < t0 + dur:
                tt = k * 0.0625
                poner(redoble, ini + tt, s_clap[: int(0.06 * TASA)] * (0.25 + 0.5 * tt / 1.5))
                k += 1 if tt < 0.75 else 0.5
                k = round(k * 2) / 2
    suaviza = np.ones(int(0.05 * TASA)) / int(0.05 * TASA)   # sin cortes bruscos entre tramos
    for k in g:
        g[k] = np.convolve(g[k], suaviza, mode="same")
    mezcla = (kick * 0.55 + clap * 0.35 + hats * 0.25) * g["r"] + bajo * 0.35 * g["b"] + \
        arp * 0.22 * g["a"] + pad * g["p"] + redoble * 0.6
    return (mezcla / max(1e-6, np.abs(mezcla).max()) * 0.55).tolist()

AVISO_Y = 1752   # franja «comenta cuántos encontraste» (None para quitarla)
BUCLE = 0.35     # segundos del fundido final hacia el principio


def render_rapido(reto, salida):
    voz = "edge:" + VOZ
    rnd_t = random.Random(3)
    partes = []
    voces = []
    for i, nv in enumerate(reto["niveles"]):
        voces.append(reels.sintetizar(voz, nv["voz"])[0])
        d_carta = max(CARTA, len(voces[-1]) / TASA + 0.2) if reto.get("suave") else CARTA
        partes += [("carta", i, d_carta), ("cuenta", i, SEGUNDOS), ("revela", i, REVELA)]
    m_fin, _ = reels.sintetizar(voz, reto["cierre"])
    partes.append(("fin", None, len(m_fin) / TASA + 1.0))
    total = sum(p[2] for p in partes)

    pista = [0.0] * int(total * TASA + TASA)
    marcas, t = [], 0.0
    for tipo, nivel, dur in partes:
        if tipo == "carta":
            reels.mezclar(pista, reels.boom(0.32), t)
            reels.mezclar(pista, reels.whoosh(0.25, 0.14), max(0, t - 0.05) if t else 0)
            # la voz entra con la carta y sigue mientras ya buscas
            reels.mezclar(pista, voces[nivel], t + 0.15)
        elif tipo == "cuenta":
            for c in range(min(12, reels_filas := reto["niveles"][nivel]["filas"])):
                reels.mezclar(pista, reels.pop(0.05), t + c * 0.3 / reels_filas)
            for s in range(SEGUNDOS):
                reels.mezclar(pista, tic(s >= SEGUNDOS - 2), t + s)
                if s >= SEGUNDOS - 2:
                    reels.mezclar(pista, tic(True, 0.08), t + s + 0.5)
            reels.mezclar(pista, reels.riser(1.2, 0.10), t + SEGUNDOS - 1.2)
        elif tipo == "revela":
            reels.mezclar(pista, reels.ding(0.10), t)
            reels.mezclar(pista, reels.boom(0.18), t)
        elif tipo == "fin":
            reels.mezclar(pista, m_fin, t + 0.1)
            reels.mezclar(pista, reels.boom(0.22), t)
        marcas.append((tipo, nivel, t, dur))
        t += dur
    if reto.get("musica") == 2:
        base = musica2(total + 1, [(m[0], m[2], m[3]) for m in marcas])
        vol = 0.9
    else:
        base, vol = musica(total + 1, bpm=132), 1.1
    for k, s in enumerate(base[:len(pista)]):
        pista[k] += s * vol

    cuadriculas = [Cuadricula(nv, 200 + i) for i, nv in enumerate(reto["niveles"])]
    with tempfile.TemporaryDirectory() as tmp:
        wav = f"{tmp}/a.wav"
        reels.guardar_wav(pista, wav)
        ff = subprocess.Popen([reels.FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                               "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a",
                               "-af", f"loudnorm=I={reels.LUFS}:TP=-1.5:LRA=11", "-c:v", "libx264", "-preset",
                               "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                               "-ar", "44100", "-t", f"{total:.2f}", "-movflags", "+faststart", str(salida)],
                              stdin=subprocess.PIPE)
        n_total = int(total * FPS)
        for n in range(n_total):
            tg = n / FPS
            tipo, nivel, t0, dur = next(m for m in marcas if m[2] <= tg < m[2] + m[3] or m is marcas[-1])
            ts = tg - t0
            if tipo == "fin":
                img = fondo(tg, 3).convert("RGBA")
                d = ImageDraw.Draw(img, "RGBA")
                cabecera(d)
                e = min(1.0, ts / 0.2)
                texto_c(d, 470, "¿EN QUÉ NIVEL", int(140 * (0.8 + 0.2 * e)))
                texto_c(d, 630, "CAÍSTE?", int(140 * (0.8 + 0.2 * e)), color=AMARILLO)
                for j, (_nom, col) in enumerate(NIVELES):
                    x = W // 2 + (j - 1) * 260
                    sal = min(1.0, max(0.0, (ts - 0.2 - j * 0.15) / 0.15))
                    if sal > 0:
                        r = int(100 * (0.6 + 0.4 * sal))
                        d.ellipse([x - r, 960 - r, x + r, 960 + r], fill=col, outline="black", width=6)
                        d.text((x, 960), str(j + 1), font=fuente(int(130 * sal) + 1), fill="white", anchor="mm",
                               stroke_width=5, stroke_fill="black")
                texto_c(d, 1130, "COMENTA TU NÚMERO", 88)
                img.alpha_composite(sprite("👇", 100), (W // 2 - 50, 1240 + int(12 * math.sin(ts * 8))))
                d = ImageDraw.Draw(img, "RGBA")
                if ts > 0.8:   # la promesa de mañana: motivo para seguir la cuenta
                    e2 = min(1.0, (ts - 0.8) / 0.2)
                    d.rounded_rectangle([110, 1370, W - 110, 1580], 40, fill=(235, 30, 60, int(235 * e2)),
                                        outline="black", width=6)
                    texto_c(d, 1400, "MAÑANA: NIVEL IMPOSIBLE", int(76 * (0.85 + 0.15 * e2)))
                    texto_c(d, 1495, "SÍGUENOS PARA NO PERDÉRTELO", 54, color=AMARILLO, borde=5)
            else:
                img = fondo(tg, nivel).convert("RGBA")
                cu = cuadriculas[nivel]
                d = ImageDraw.Draw(img, "RGBA")
                nombre, col = NIVELES[nivel]
                arriba = reto["gancho"] if nivel == 0 else "ENCUENTRA EL DISTINTO"
                if tipo == "carta":
                    cabecera(d)
                    suave = reto.get("suave", False)
                    if suave and nivel == 0:   # gancho con su emoji, que entra con un saltito
                        e = min(1.0, max(0.0, (ts - 0.05) / 0.25))
                        if e > 0:
                            texto_c(d, 250, arriba, int(84 * (0.8 + 0.2 * e)), color=AMARILLO)
                            em = sprite(reto["gancho_emoji"], int(230 * (0.6 + 0.4 * e)))
                            img.alpha_composite(em, (W // 2 - em.width // 2,
                                                     520 - em.height // 2 + int(10 * math.sin(ts * 7))))
                    else:
                        texto_c(d, 250, arriba, 84, color=AMARILLO)
                    carta(img, d, nivel, ts, suave)
                    if not suave and ts < 0.07:   # destello en el golpe
                        img = Image.blend(img, Image.new("RGBA", (W, H), (255, 255, 255, 255)), 0.45)
                else:
                    if tipo == "cuenta":
                        entrada_cascada(img, cu, ts)
                    else:
                        img.alpha_composite(cu.panel)
                        img.alpha_composite(cu.capa_tenue)
                    d = ImageDraw.Draw(img, "RGBA")
                    cabecera(d, f"NIVEL {nivel + 1} · {nombre}", col)
                    if reto.get("texto_cuenta"):
                        texto_c(d, 320, reto["texto_cuenta"], 76)
                    else:
                        texto_c(d, 320, arriba if tipo == "cuenta" else "ENCUENTRA EL DISTINTO", 76,
                                color=AMARILLO if nivel == 0 and tipo == "cuenta" else "white")
                    if tipo == "cuenta":
                        quedan = SEGUNDOS - ts
                        reloj(d, quedan, SEGUNDOS)
                        if quedan < 1.5:   # urgencia: borde rojo que late y temblor
                            a = int(110 * (0.5 + 0.5 * math.sin(ts * 18)))
                            for k in range(6):
                                d.rectangle([k * 8, k * 8, W - k * 8, H - k * 8], outline=(235, 30, 60, a // (k + 1)),
                                            width=8)
                            sx = rnd_t.randint(-6, 6)
                            img = img.transform(img.size, Image.AFFINE, (1, 0, sx, 0, 1, rnd_t.randint(-6, 6)))
                            d = ImageDraw.Draw(img, "RGBA")
                    else:
                        cx, cy = cu.centro(*cu.pos)
                        pulso = 1 + 0.25 * math.sin(min(1.0, ts / 0.3) * math.pi / 2) + 0.05 * math.sin(ts * 12)
                        s = cu.dist.resize((int(cu.dist.width * pulso * 1.3), int(cu.dist.height * pulso * 1.3)))
                        r = int(cu.celda * 0.8 * pulso)
                        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=AMARILLO, width=12)
                        img.alpha_composite(s, (cx - s.width // 2, cy - s.height // 2))
                        d = ImageDraw.Draw(img, "RGBA")
                        texto_c(d, 1560, "¡AQUÍ ESTABA!", 110, color=AMARILLO)
                        if ts < 0.1:
                            img = Image.blend(img, Image.new("RGBA", (W, H), (255, 255, 255, 255)), 0.35)
                            d = ImageDraw.Draw(img, "RGBA")
            d = ImageDraw.Draw(img, "RGBA")
            if tipo != "fin" and AVISO_Y:   # la petición de comentar se ve durante todo el vídeo
                f = fuente(46)
                s = "COMENTA CUÁNTOS ENCONTRASTE"
                w = d.textlength(s, font=f) + 120
                d.rounded_rectangle([(W - w) / 2, AVISO_Y, (W + w) / 2, AVISO_Y + 78], 39, fill=(0, 0, 0, 150))
                d.text(((W - w) / 2 + 30, AVISO_Y + 12), s, font=f, fill="white")
                img.alpha_composite(sprite("👇", 52), (int((W + w) / 2 - 78), AVISO_Y + 13))
                d = ImageDraw.Draw(img, "RGBA")
            d.rectangle([0, 0, int(W * n / n_total), 12], fill=AMARILLO)
            if n == 0:
                primero = img.copy()
            elif tg > total - BUCLE:   # se funde con el primer fotograma: al repetirse no se nota el corte
                img = Image.blend(img, primero, (tg - (total - BUCLE)) / BUCLE)
            ff.stdin.write(img.convert("RGB").tobytes())
        ff.stdin.close()
        if ff.wait() != 0:
            sys.exit("ffmpeg falló")
    print(f"OK {salida.name}: {total:.1f} s")


if __name__ == "__main__":
    (BASE / "muestras").mkdir(exist_ok=True)
    ids = sys.argv[1:] or [RETOS[-1]["id"]]
    for r in RETOS:
        if r["id"] in ids:
            (render_rapido if r.get("rapido") else render)(r, BASE / "muestras" / f"reto_{r['id']}.mp4")
