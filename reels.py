"""Crea reels verticales (1080x1920): fondo 3D en movimiento + voz en off + subtítulos
grandes con palabra clave resaltada + efectos de sonido.

Piezas:
  guiones.json      gancho + bloques + cierre de cada reel
  posts*.json       texto del post (caption y hashtags)
  fondos3d/*.mp4    fondos 3D en bucle (escenas3d.py + preparar_fondos() de aquí)
  voces/            voz de Piper (gratis, sin internet)
Necesita un Python con piper-tts y pillow (Piper aún no va con Python 3.15):
    py install 3.12
    py -V:3.12 -m venv C:\\venv-voz
    C:\\venv-voz\\Scripts\\python -m pip install piper-tts pillow
    C:\\venv-voz\\Scripts\\python -m piper.download_voices --data-dir voces es_ES-davefx-medium
Uso:
    C:\\venv-voz\\Scripts\\python reels.py          -> todos
    C:\\venv-voz\\Scripts\\python reels.py 01 05    -> solo esos
Música: la pone Instagram al publicar (canción en tendencia, ver publicar.py).
        Si además hay un .mp3 en musica/, se mezcla muy bajito dentro del vídeo.
Salida: reels/<id>.mp4 + reels/<id>.txt
"""
import json
import math
import random
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from array import array
from pathlib import Path

from PIL import Image, ImageDraw
from piper import PiperVoice, SynthesisConfig

from generar import BASE, CFG, NEGRITA, TITULO, partir

W, H = 1080, 1920
FPS = 30
IZQ, DER = 90, 160           # a la derecha van los botones de Instagram
ANCHO = W - IZQ - DER
Y_ETIQUETA = 600
Y_TEXTO = 700
PAUSA = 0.22
POP = 5                      # fotogramas de entrada de cada subtítulo
PUNCH = 8                    # fotogramas del zoom al cambiar de escena
VOZ = BASE / "voces" / "es_ES-davefx-medium.onnx"
VELOCIDAD = 0.9
TASA = 22050
ESCENAS = ["tunel", "red", "cerebro", "galaxia"]
FONDOS = BASE / "fondos3d"

FFMPEG = shutil.which("ffmpeg") or next(
    (str(p) for p in Path.home().glob("AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg*/*/bin/ffmpeg.exe")),
    "ffmpeg")


# ---------- Fondos 3D ----------
def preparar_fondos():
    """Une los PNG de Blender en un vídeo por escena, con brillo (bloom) y algo oscurecido."""
    for e in ESCENAS:
        destino = FONDOS / f"{e}.mp4"
        pngs = FONDOS / e / "0001.png"
        if destino.exists() or not pngs.exists():
            continue
        # la mezcla "screen" se hace en RGB (en YUV estropea los colores)
        filtro = (f"scale={W}:{H}:flags=lanczos,format=gbrp,split[a][b];[b]gblur=sigma=22[g];"
                  "[a][g]blend=all_mode=screen,format=yuv420p,eq=brightness=-0.03:saturation=1.1")
        subprocess.run([FFMPEG, "-v", "error", "-y", "-framerate", str(FPS), "-i", str(FONDOS / e / "%04d.png"),
                        "-filter_complex", filtro, "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                        "-pix_fmt", "yuv420p", str(destino)], check=True)
        print("Fondo listo:", destino.name)


class Fondo:
    """Lee fotogramas de un fondo en bucle, empezando en un punto al azar."""
    def __init__(self, escena):
        inicio = random.uniform(0, 7)
        self.p = subprocess.Popen(
            [FFMPEG, "-v", "error", "-stream_loop", "-1", "-ss", f"{inicio:.2f}", "-i", str(FONDOS / f"{escena}.mp4"),
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)

    def siguiente(self):
        return Image.frombytes("RGB", (W, H), self.p.stdout.read(W * H * 3))

    def cerrar(self):
        self.p.kill()
        self.p.wait()


# ---------- Audio ----------
def sintetizar(voz, texto):
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as t:
        ruta = Path(t.name)
    with wave.open(str(ruta), "wb") as w:
        voz.synthesize_wav(texto, w, syn_config=SynthesisConfig(length_scale=VELOCIDAD))
    with wave.open(str(ruta)) as w:
        datos = array("h", w.readframes(w.getnframes()))
    ruta.unlink()
    return [s / 32768 for s in datos]


def whoosh(dur=0.45, vol=0.22):
    random.seed(11)
    n, out, prev = int(TASA * dur), [], 0.0
    for i in range(n):
        t = i / n
        corte = 0.02 + 0.5 * t                      # el filtro se abre: sensación de barrido
        prev += corte * (random.uniform(-1, 1) - prev)
        out.append(prev * vol * math.sin(math.pi * t) ** 1.5 * 3)
    return out


def pop(vol=0.12):
    n = int(TASA * 0.07)
    return [vol * math.sin(2 * math.pi * (900 - 500 * i / n) * i / TASA) * (1 - i / n) ** 3 for i in range(n)]


def mezclar(pista, sonido, en_seg):
    i0 = int(en_seg * TASA)
    for k, s in enumerate(sonido):
        if i0 + k < len(pista):
            pista[i0 + k] += s


def guardar_wav(pista, ruta):
    pico = max(1e-6, max(abs(s) for s in pista))
    g = min(1.0, 0.95 / pico)
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TASA)
        w.writeframes(array("h", (int(max(-1, min(1, s * g)) * 32767) for s in pista)).tobytes())


# ---------- Subtítulos ----------
def trocear(texto, max_palabras=4):
    trozos, actual = [], []
    for p in texto.split():
        actual.append(p)
        if len(actual) >= max_palabras or re.search(r"[.,:;?!]$", p):
            trozos.append(" ".join(actual))
            actual = []
    if actual:
        trozos.append(" ".join(actual))
    return trozos


NUMEROS = set("""uno dos tres cuatro cinco seis siete ocho nueve diez veinte veintiún treinta cuarenta
cincuenta sesenta setenta ochenta noventa cien ciento doscientos trescientos mil mitad doble triple
mayoría minoría nadie nunca siempre todos""".split())
RELLENO = set("""parece sigues también porque cuando después entonces aunque mientras siguiente primera
primero primer demasiado bastante realmente simplemente todavía estaban estaba tenían hacían decía
creían creemos piensas pregúntate cualquier alguien personas persona""".split())


def clave(texto, titulo=""):
    """Palabra a resaltar: un número o cantidad; si no, una del título del bloque;
    si no, una palabra larga con contenido. Puede no resaltar nada."""
    limpias = [re.sub(r"[^\wáéíóúüñÁÉÍÓÚÜÑ]", "", p) for p in texto.split()]
    limpias = [p for p in limpias if p]
    for p in limpias:
        if p.isdigit() or p.lower() in NUMEROS:
            return p
    del_titulo = {w.lower() for w in re.findall(r"\w+", titulo) if len(w) >= 4}
    for p in limpias:
        if p.lower() in del_titulo:
            return p
    candidatas = [p for p in limpias if len(p) >= 7 and p.lower() not in RELLENO]
    return max(candidatas, key=len) if candidatas else None


def capa_texto(texto, tam, resaltar=True, titulo=""):
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    while True:
        f = TITULO(tam)
        lineas = partir(tmp, texto, f, ANCHO)
        if len(lineas) <= 4 or tam <= 60:
            break
        tam -= 6
    alto = int(tam * 1.2)
    img = Image.new("RGBA", (ANCHO + 20, alto * len(lineas) + 30), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    k = clave(texto, titulo) if resaltar else None
    borde = max(3, tam // 16)
    for i, linea in enumerate(lineas):
        x = 10 + (ANCHO - d.textlength(linea, font=f)) / 2
        for palabra in linea.split(" "):
            limpia = re.sub(r"[^\wáéíóúüñÁÉÍÓÚÜÑ]", "", palabra)
            color = CFG["acento"] if k and limpia == k else CFG["texto"]
            d.text((x, i * alto), palabra, font=f, fill=color, stroke_width=borde, stroke_fill="#050A14")
            x += d.textlength(palabra + " ", font=f)
    return img


def centrado(d, y, texto, f, color):
    d.text((IZQ + (ANCHO - d.textlength(texto, font=f)) / 2, y), texto, font=f, fill=color,
           stroke_width=3, stroke_fill="#050A14")


# ---------- Guion -> escenas ----------
def planificar(guion, post, voz):
    """Devuelve (lista de escenas, pista de audio). Cada escena: (segmento, etiqueta, texto, dur, es_gancho)."""
    segmentos = [(post["etiqueta"].upper(), guion["gancho"], True)]
    for i, b in enumerate(guion["bloques"], 1):
        segmentos.append((f"{i:02d} · {b['titulo'].upper()}", b["voz"], False))
    segmentos.append(("SÍGUEME PARA MÁS", guion["cierre"], False))

    pista, lista, t = [], [], 0.0
    silencio = [0.0] * int(TASA * PAUSA)
    marcas = []
    for n, (etiqueta, texto, es_gancho) in enumerate(segmentos):
        voz_seg = sintetizar(voz, texto)
        dur = (len(voz_seg) + len(silencio)) / TASA
        pista += voz_seg + silencio
        marcas.append(("whoosh", t))
        if es_gancho:
            lista.append((n, etiqueta, texto, dur, True))
        else:
            trozos = trocear(texto)
            pesos = [len(x) + 4 for x in trozos]
            tt = t
            for x, p in zip(trozos, pesos):
                d = dur * p / sum(pesos)
                lista.append((n, etiqueta, x, d, False))
                marcas.append(("pop", tt))
                tt += d
        t += dur
    pista += [0.0] * int(TASA * 0.3)
    for tipo, en in marcas:
        if en > 0.05:  # el primer fotograma ya es el gancho: sin efecto delante de la voz
            mezclar(pista, whoosh() if tipo == "whoosh" else pop(), max(0, en - (0.12 if tipo == "whoosh" else 0)))
    return lista, pista


# ---------- Render ----------
def render(guion, post, voz):
    salida = BASE / "reels" / f"{guion['id']}.mp4"
    random.seed(int(guion["id"]))
    lista, pista = planificar(guion, post, voz)
    total = sum(e[3] for e in lista)
    n_total = int(total * FPS) + 1
    orden = ESCENAS[:]
    random.shuffle(orden)
    orden.remove("tunel")
    orden.insert(0, "tunel")   # el gancho siempre con el túnel: es el que más engancha

    with tempfile.TemporaryDirectory() as t:
        audio = Path(t) / "audio.wav"
        guardar_wav(pista, audio)
        cmd = [FFMPEG, "-v", "error", "-y",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               "-i", str(audio)]
        musica = sorted((BASE / "musica").glob("*.mp3")) if (BASE / "musica").exists() else []
        if musica:
            cmd += ["-stream_loop", "-1", "-i", str(random.choice(musica)),
                    "-filter_complex", "[2:a]volume=0.12[m];[1:a][m]amix=inputs=2:duration=first:normalize=0[a]",
                    "-map", "0:v", "-map", "[a]"]
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(salida)]
        ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)

        f_etq = NEGRITA(42)
        # franja oscura difuminada detrás del texto, para leer bien sobre el 3D
        negro = Image.new("RGB", (W, H), "#03060D")
        mascara = Image.new("L", (W, H), 0)
        dm = ImageDraw.Draw(mascara)
        for y in range(450, 1500):
            dist = abs(y - 950) / 520
            dm.line([(0, y), (W, y)], fill=int(170 * max(0, 1 - dist ** 2)))
        n, seg_actual, fondo, k_seg = 0, None, None, 0
        for seg, etiqueta, texto, dur, es_gancho in lista:
            if seg != seg_actual:  # nueva escena 3D en cada bloque
                if fondo:
                    fondo.cerrar()
                fondo = Fondo(orden[seg % len(orden)])
                seg_actual, k_seg = seg, 0
            capa = capa_texto(texto, 104 if es_gancho else 96, resaltar=not es_gancho,
                              titulo=etiqueta.split("·")[-1])
            y0 = Y_TEXTO if es_gancho else max(Y_TEXTO, 900 - capa.height // 2)
            for k in range(max(1, round(dur * FPS))):
                if n >= n_total:
                    break
                img = fondo.siguiente()
                if k_seg < PUNCH:  # zoom de entrada que se relaja + destello
                    z = 1 + 0.10 * (1 - k_seg / PUNCH) ** 2
                    cw, ch = int(W / z), int(H / z)
                    img = img.crop(((W - cw) // 2, (H - ch) // 2, (W + cw) // 2, (H + ch) // 2)).resize((W, H))
                    if k_seg < 2 and n > 0:
                        img = Image.blend(img, Image.new("RGB", (W, H), "white"), 0.35 if k_seg == 0 else 0.15)
                img.paste(negro, (0, 0), mascara)
                d = ImageDraw.Draw(img)
                centrado(d, Y_ETIQUETA, etiqueta, f_etq, CFG["acento"])
                centrado(d, 1400, CFG["usuario"], NEGRITA(36), CFG["suave"])
                if k < POP and not es_gancho:
                    p = (k + 1) / POP
                    esc = 0.85 + 0.15 * p
                    c = capa.resize((int(capa.width * esc), int(capa.height * esc)))
                    c.putalpha(c.getchannel("A").point(lambda v: int(v * min(1, p * 1.4))))
                    img.paste(c, (IZQ - 10 + (capa.width - c.width) // 2, y0 + (capa.height - c.height) // 2), c)
                else:
                    img.paste(capa, (IZQ - 10, y0), capa)
                d.rectangle([0, 0, int(W * n / n_total), 12], fill=CFG["acento"])
                ff.stdin.write(img.tobytes())
                n += 1
                k_seg += 1
        if fondo:
            fondo.cerrar()
        ff.stdin.close()
        if ff.wait() != 0:
            sys.exit(f"ffmpeg falló con el reel {guion['id']}")

    texto = post["caption"].strip() + "\n\n" + " ".join(post["hashtags"] + ["#reels"])
    salida.with_suffix(".txt").write_text(texto, encoding="utf-8")
    print(f"OK reel {guion['id']}: {total:.1f} s -> {salida.name}")


if __name__ == "__main__":
    preparar_fondos()
    posts = {}
    for archivo in sorted(BASE.glob("posts*.json")):
        for p in json.loads(archivo.read_text(encoding="utf-8-sig")):
            posts[p["id"]] = p
    guiones = json.loads((BASE / "guiones.json").read_text(encoding="utf-8-sig"))
    (BASE / "reels").mkdir(exist_ok=True)
    voz = PiperVoice.load(str(VOZ))
    filtro = [a for a in sys.argv[1:] if a.isdigit()]
    for g in guiones:
        if not filtro or g["id"] in filtro:
            render(g, posts[g["id"]], voz)
