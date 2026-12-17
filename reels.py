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
PAUSA = 0.12                 # respiro entre frases (antes había ~0.8 s de silencio)
POP = 5                      # fotogramas de entrada de cada subtítulo
PUNCH = 8                    # fotogramas del zoom al cambiar de escena
MINI_PUNCH = 6               # fotogramas del zoom pequeño en cada subtítulo nuevo
LUFS = -14                   # sonoridad final, la habitual en reels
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
        # la galaxia sale casi negra: más brillo, más halo y más color
        sigma, ajuste = (34, "eq=brightness=-0.02:contrast=1.3:saturation=1.6:gamma=1.2") if e == "galaxia" \
            else (22, "eq=brightness=-0.03:saturation=1.1")
        filtro = (f"scale={W}:{H}:flags=lanczos,format=gbrp,split[a][b];[b]gblur=sigma={sigma}[g];"
                  f"[a][g]blend=all_mode=screen,format=yuv420p,{ajuste}")
        subprocess.run([FFMPEG, "-v", "error", "-y", "-framerate", str(FPS), "-i", str(FONDOS / e / "%04d.png"),
                        "-filter_complex", filtro, "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                        "-pix_fmt", "yuv420p", str(destino)], check=True)
        print("Fondo listo:", destino.name)


# "look" común para todos los clips reales: contraste, sombras frías y luces cálidas (teal & orange),
# bordes oscurecidos y un poco de grano, para que parezcan de la misma cuenta y no un collage
LOOK = ("eq=brightness=-0.03:contrast=1.12:saturation=1.08,"
        "colorbalance=rs=-0.06:gs=-0.01:bs=0.07:rh=0.07:gh=0.01:bh=-0.06,"
        "vignette=angle=PI/4.5,noise=alls=6:allf=t")


class Fondo:
    """Lee fotogramas de un fondo en bucle, empezando en un punto al azar.
    escena = nombre de una escena 3D, o ruta a un clip de vídeo real (se recorta a vertical)."""
    def __init__(self, escena):
        if isinstance(escena, Path):  # clip real: llenar 9:16, oscurecer un poco y dar algo de color
            entrada, inicio = escena, random.uniform(0, 1.5)
            filtro = ["-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},{LOOK}"]
        else:
            entrada, inicio, filtro = FONDOS / f"{escena}.mp4", random.uniform(0, 7), []
        self.p = subprocess.Popen(
            [FFMPEG, "-v", "error", "-stream_loop", "-1", "-ss", f"{inicio:.2f}", "-i", str(entrada), *filtro,
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)

    def siguiente(self):
        return Image.frombytes("RGB", (W, H), self.p.stdout.read(W * H * 3))

    def cerrar(self):
        self.p.kill()
        self.p.wait()


# ---------- Clips reales (Pixabay, gratis) ----------
CLIPS = BASE / "clips"


def clave_pixabay():
    ruta = BASE / "pixabay.txt"   # la clave vive solo en este archivo, que nunca se sube a GitHub
    return ruta.read_text(encoding="utf-8-sig").strip() if ruta.exists() else ""


_clip_modelo = None


def ordenar_por_parecido(consulta, candidatos):
    """Ordena los clips por lo bien que su miniatura encaja con la búsqueda, usando el modelo CLIP
    (gratis, en local). Así se descartan clips como «un ciervo con crotal» al buscar «price tag».
    Si CLIP no está instalado, deja el orden de Pixabay."""
    global _clip_modelo
    try:
        import io
        import urllib.request
        import open_clip
        import torch
    except ImportError:
        return candidatos
    if _clip_modelo is None:
        modelo, _, prep = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")
        _clip_modelo = (modelo.eval(), prep, open_clip.get_tokenizer("ViT-B-32"))
    modelo, prep, tok = _clip_modelo
    miniaturas = CLIPS / "miniaturas"
    miniaturas.mkdir(exist_ok=True)
    imgs, validos = [], []
    for h in candidatos:
        ruta = miniaturas / f"{h['id']}.jpg"
        try:
            if not ruta.exists():
                pet = urllib.request.Request(h["thumb"], headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(pet, timeout=30) as r:
                    ruta.write_bytes(r.read())
            imgs.append(prep(Image.open(io.BytesIO(ruta.read_bytes())).convert("RGB")))
            validos.append(h)
        except Exception:
            continue
    if not validos:
        return candidatos
    with torch.no_grad():
        fi = modelo.encode_image(torch.stack(imgs))
        ft = modelo.encode_text(tok([f"a photo of {consulta}"]))
        fi /= fi.norm(dim=-1, keepdim=True)
        ft /= ft.norm(dim=-1, keepdim=True)
        notas = (fi @ ft.T).squeeze(1).tolist()
    for h, nota in zip(validos, notas):
        h["nota_clip"] = round(nota, 3)
    return sorted(validos, key=lambda h: -h["nota_clip"])


def buscar_clip(consulta, usados):
    """Devuelve la ruta a un clip de Pixabay para la búsqueda (descargado una vez y guardado en clips/)."""
    import urllib.parse
    import urllib.request
    CLIPS.mkdir(exist_ok=True)
    cache = CLIPS / "busquedas.json"
    datos = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    if consulta not in datos or (datos[consulta] and "thumb" not in datos[consulta][0]):
        q = urllib.parse.urlencode(dict(key=clave_pixabay(), q=consulta, per_page=30, safesearch="true",
                                        video_type="film"))
        pet = urllib.request.Request(f"https://pixabay.com/api/videos/?{q}", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(pet, timeout=30) as r:
            hits = json.load(r)["hits"]
        datos[consulta] = [{"id": h["id"], "url": h["videos"]["medium"]["url"], "dur": h["duration"],
                            "thumb": h["videos"]["medium"].get("thumbnail", "")}
                           for h in hits if h["videos"]["medium"]["url"] and h["videos"]["medium"]["height"] >= 1080]
        cache.write_text(json.dumps(datos, indent=1), encoding="utf-8")
    candidatos = [h for h in datos[consulta] if h["id"] not in usados and h["dur"] >= 4]
    candidatos = ordenar_por_parecido(consulta, candidatos[:12]) + candidatos[12:]
    for h in candidatos:
        usados.add(h["id"])
        ruta = CLIPS / f"{h['id']}.mp4"
        if not ruta.exists():
            pet = urllib.request.Request(h["url"], headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(pet, timeout=120) as r:
                ruta.write_bytes(r.read())
        return ruta
    print(f"  sin clip para «{consulta}»: uso fondo 3D")
    return None


def plan_clips(guion, lista):
    """Qué clip empieza en cada subtítulo: uno nuevo cada 2 subtítulos, y dos en el gancho."""
    if not guion.get("clips") or not clave_pixabay():
        return {}, None
    usados, plan, cuenta = set(), {}, {}
    for i, (seg, *_resto) in enumerate(lista):
        j = cuenta.get(seg, 0)
        cuenta[seg] = j + 1
        if j % 2 == 0:
            consultas = guion["clips"][seg]
            k = j // 2
            # si una búsqueda no da nada, se prueban las otras del mismo segmento
            for q in consultas[k % len(consultas):] + consultas[:k % len(consultas)]:
                plan[i] = buscar_clip(q, usados)
                if plan[i]:
                    break
    gancho = guion["clips"][0]
    segundo = buscar_clip(gancho[1 % len(gancho)], usados)
    return plan, segundo


# ---------- Audio ----------
VOZ_EDGE = "es-MX-JorgeNeural"     # voz neuronal de Microsoft (gratis vía edge-tts, necesita internet)
RITMO_EDGE = "+25%"


def sintetizar_edge(texto, nombre=VOZ_EDGE):
    """Devuelve (muestras, [inicio de cada palabra en s]). Usa el paquete edge-tts."""
    import asyncio
    import edge_tts

    async def pedir():
        mp3, palabras = bytearray(), []
        com = edge_tts.Communicate(texto, nombre, rate=RITMO_EDGE, boundary="WordBoundary")
        async for trozo in com.stream():
            if trozo["type"] == "audio":
                mp3 += trozo["data"]
            elif trozo["type"] == "WordBoundary":
                palabras.append(trozo["offset"] / 1e7)
        return bytes(mp3), palabras

    mp3, palabras = asyncio.run(pedir())
    pcm = subprocess.run([FFMPEG, "-v", "error", "-i", "-", "-f", "s16le", "-ac", "1", "-ar", str(TASA), "-"],
                         input=mp3, capture_output=True, check=True).stdout
    muestras = [s / 32768 for s in array("h", pcm)]
    # edge-tts deja silencio al principio y al final de cada frase: se recorta
    # (con un margen mínimo) para que la voz vaya seguida, sin huecos entre frases
    umbral, margen = 0.01, int(TASA * 0.03)
    ini = next((i for i, s in enumerate(muestras) if abs(s) > umbral), 0)
    fin = next((i for i in range(len(muestras) - 1, -1, -1) if abs(muestras[i]) > umbral), len(muestras) - 1)
    ini, fin = max(0, ini - margen), min(len(muestras), fin + margen * 2)
    desplazamiento = ini / TASA
    return muestras[ini:fin], [max(0.0, p - desplazamiento) for p in palabras]


def sintetizar_frases(texto, nombre):
    """Sintetiza frase a frase y las une con un respiro corto: edge-tts deja ~0.7 s tras cada punto."""
    frases = [f for f in re.split(r"(?<=[.?!])\s+", texto) if f]
    muestras, palabras = [], []
    for i, f in enumerate(frases):
        m, p = sintetizar_edge(f, nombre)
        base = len(muestras) / TASA
        palabras += [base + x for x in p]
        muestras += m + ([0.0] * int(TASA * 0.12) if i < len(frases) - 1 else [])
    return muestras, palabras


def sintetizar(voz, texto):
    if isinstance(voz, str) and voz.startswith("edge"):
        return sintetizar_frases(texto, voz.split(":", 1)[1] if ":" in voz else VOZ_EDGE)
    return sintetizar_piper(voz, texto), None


def sintetizar_piper(voz, texto):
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


def boom(vol=0.35):
    """Golpe grave (sub) con un clic al principio."""
    n = int(TASA * 0.55)
    return [vol * (math.sin(2 * math.pi * (38 + 60 * math.exp(-i / (TASA * 0.04))) * i / TASA) * math.exp(-i / (TASA * 0.16))
                   + (0.5 * random.uniform(-1, 1) if i < TASA * 0.004 else 0)) for i in range(n)]


def ding(vol=0.10):
    """Campanita brillante para la palabra clave / revelación."""
    n = int(TASA * 0.7)
    return [vol * (math.sin(2 * math.pi * 1568 * i / TASA) + 0.5 * math.sin(2 * math.pi * 3136 * i / TASA))
            * math.exp(-i / (TASA * 0.18)) for i in range(n)]


def riser(dur=0.75, vol=0.12):
    """Barrido que sube de tono y de volumen hasta la revelación."""
    random.seed(7)
    n, out, prev, fase = int(TASA * dur), [], 0.0, 0.0
    for i in range(n):
        t = i / n
        prev += (0.05 + 0.6 * t) * (random.uniform(-1, 1) - prev)
        fase += 2 * math.pi * (200 + 1400 * t * t) / TASA
        out.append(vol * t ** 2 * (prev * 1.5 + 0.4 * math.sin(fase)))
    return out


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


def capa_texto(texto, tam, resaltar=True, titulo="", activa=None):
    """activa = índice de la palabra que se está diciendo (karaoke); si es None, resalta la palabra clave."""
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
    k = clave(texto, titulo) if resaltar and activa is None else None
    borde = max(3, tam // 16)
    idx = 0
    for i, linea in enumerate(lineas):
        x = 10 + (ANCHO - d.textlength(linea, font=f)) / 2
        for palabra in linea.split(" "):
            limpia = re.sub(r"[^\wáéíóúüñÁÉÍÓÚÜÑ]", "", palabra)
            if activa is not None:
                color = CFG["acento"] if idx == activa else CFG["texto"]
            else:
                color = CFG["acento"] if k and limpia == k else CFG["texto"]
            idx += 1
            d.text((x, i * alto), palabra, font=f, fill=color, stroke_width=borde, stroke_fill="#050A14")
            x += d.textlength(palabra + " ", font=f)
    return img


# ---------- Estilo 2: subtítulos tipo TikTok (letra gruesa, mayúsculas, sin franja) ----------
FUENTE2 = BASE / "fuentes" / "Anton-Regular.ttf"     # Google Fonts, licencia OFL (gratis)
AMARILLO = "#FFD60A"
Y_TEXTO2 = 1060


def capa_texto2(texto, activa=None, tam=128):
    from PIL import ImageFilter, ImageFont
    texto = texto.upper()
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    while True:
        f = ImageFont.truetype(str(FUENTE2), tam)
        lineas = partir(tmp, texto, f, ANCHO)
        if len(lineas) <= 2 or tam <= 80:
            break
        tam -= 8
    alto = int(tam * 1.12)
    img = Image.new("RGBA", (ANCHO + 40, alto * len(lineas) + 50), (0, 0, 0, 0))
    sombra = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d, ds = ImageDraw.Draw(img), ImageDraw.Draw(sombra)
    idx = 0
    for i, linea in enumerate(lineas):
        x = 20 + (ANCHO - d.textlength(linea, font=f)) / 2
        for palabra in linea.split(" "):
            color = AMARILLO if idx == activa else "white"
            ds.text((x + 5, i * alto + 9), palabra, font=f, fill=(0, 0, 0, 170))
            d.text((x, i * alto), palabra, font=f, fill=color, stroke_width=max(6, tam // 14), stroke_fill="black")
            x += d.textlength(palabra + " ", font=f)
            idx += 1
    sombra = sombra.filter(ImageFilter.GaussianBlur(7))
    sombra.alpha_composite(img)
    return sombra


def arriba(d, texto):
    """Nombre de la cuenta centrado en todo el ancho, arriba (estilo 2 y portada)."""
    f = NEGRITA(34)
    d.text(((W - d.textlength(texto, font=f)) / 2, 210), texto, font=f, fill="#E8E8E8", stroke_width=3, stroke_fill="black")


def centrado(d, y, texto, f, color):
    d.text((IZQ + (ANCHO - d.textlength(texto, font=f)) / 2, y), texto, font=f, fill=color,
           stroke_width=3, stroke_fill="#050A14")


# ---------- Guion -> escenas ----------
def planificar(guion, post, voz):
    """Devuelve (lista de escenas, pista de audio). Cada escena: (segmento, etiqueta, texto, dur, es_gancho)."""
    estilo2 = guion.get("estilo") == 2   # estilo 2: todo en trozos de 3 palabras con karaoke, también el gancho
    segmentos = [(post["etiqueta"].upper(), guion["gancho"], not estilo2)]
    revelacion = [False]
    for i, b in enumerate(guion["bloques"], 1):
        segmentos.append((f"{i:02d} · {b['titulo'].upper()}", b["voz"], False))
        revelacion.append(b.get("revelacion", False))
    segmentos.append(("SÍGUEME PARA MÁS", guion["cierre"], False))
    revelacion.append(estilo2)   # en estilo 2 el cierre (la petición de compartir) también suena a revelación

    pista, lista, t = [], [], 0.0
    silencio = [0.0] * int(TASA * PAUSA)
    marcas = []
    for n, (etiqueta, texto, es_gancho) in enumerate(segmentos):
        # "Dos. Solo te fijas..." -> la voz lee "Dos, Solo..." para no hacer una pausa larga tras el número
        # (mismo número de palabras, así el karaoke sigue cuadrando; el subtítulo conserva el punto)
        voz_seg, palabras = sintetizar(voz, re.sub(r"^((?:Y )?\w+)\.\s", r"\1, ", texto))
        dur = (len(voz_seg) + len(silencio)) / TASA
        pista += voz_seg + silencio
        marcas.append(("whoosh", t))
        if estilo2 and n > 0:
            marcas.append(("boom", t))
            if revelacion[n]:
                marcas.append(("riser", t))
                marcas.append(("ding", t))
        if es_gancho:
            lista.append((n, etiqueta, texto, dur, True, None))
        else:
            trozos = trocear(texto, 3 if estilo2 else 4)
            n_pal = [len(x.split()) for x in trozos]
            if palabras and len(palabras) == sum(n_pal):
                # tiempos reales de cada palabra: cada trozo empieza cuando se dice su primera palabra
                inicios, i = [], 0
                for c in n_pal:
                    inicios.append(palabras[i])
                    i += c
                inicios[0] = 0.0
                fines = inicios[1:] + [dur]
                rel, i = [], 0
                for c, ini in zip(n_pal, inicios):
                    rel.append([palabras[i + j] - ini for j in range(c)])
                    i += c
            else:  # sin tiempos (Piper): reparto proporcional al largo
                pesos = [len(x) + 4 for x in trozos]
                inicios, acc = [], 0.0
                for p in pesos:
                    inicios.append(acc)
                    acc += dur * p / sum(pesos)
                fines = inicios[1:] + [dur]
                rel = [None] * len(trozos)
            for x, ini, fin, r in zip(trozos, inicios, fines, rel):
                lista.append((n, etiqueta, x, fin - ini, False, r))
                marcas.append(("pop", t + ini))
        t += dur
    pista += [0.0] * int(TASA * 0.3)
    sonidos = {  # (sonido, cuánto antes de la marca empieza)
        "whoosh": (whoosh(0.32, 0.16), 0.30),   # termina justo cuando empieza a hablar (antes tapaba "Uno", "Dos"...)
        "pop": (pop(0.07 if estilo2 else 0.12), 0.0),
        # el golpe y la campanita suenan justo ANTES de la voz: encima tapaban la primera sílaba
        # (con Dalia, Whisper oía «Endiaselo» en vez de «Envíaselo»)
        "boom": (boom(0.28), 0.10),
        "riser": (riser(), 0.85),               # sube y termina en la revelación
        "ding": (ding(0.06), 0.32),
    }
    for tipo, en in marcas:
        if en > 0.05:  # el primer fotograma ya es el gancho: sin efecto delante de la voz
            sonido, antes = sonidos[tipo]
            mezclar(pista, sonido, max(0, en - antes))
    return lista, pista


def portada(guion, clip, destino):
    """Portada del reel (se ve en el perfil): fotograma del primer clip + título grande."""
    from PIL import ImageFont
    titulo = guion.get("portada")
    if not titulo or not clip:
        return
    crudo = subprocess.run([FFMPEG, "-v", "error", "-ss", "1", "-i", str(clip), "-frames:v", "1", "-vf",
                            f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},{LOOK}",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    img = Image.frombytes("RGB", (W, H), crudo)
    img = Image.blend(img, Image.new("RGB", (W, H), "black"), 0.45)
    d = ImageDraw.Draw(img)
    palabras = titulo.upper().split()
    # 2-3 líneas, la última en amarillo
    corte = [palabras[i:i + 2] for i in range(0, len(palabras), 2)]
    tam = 190
    f = ImageFont.truetype(str(FUENTE2), tam)
    while max(d.textlength(" ".join(l), font=f) for l in corte) > W - 140 and tam > 90:
        tam -= 10
        f = ImageFont.truetype(str(FUENTE2), tam)
    alto = int(tam * 1.1)
    y = (H - alto * len(corte)) // 2 - 60
    for i, linea in enumerate(corte):
        texto = " ".join(linea)
        x = (W - d.textlength(texto, font=f)) / 2
        d.text((x, y + i * alto), texto, font=f, fill=AMARILLO if i == len(corte) - 1 else "white",
               stroke_width=10, stroke_fill="black")
    arriba(d, CFG["usuario"])
    img.save(destino, quality=92)


# ---------- Render ----------
def render(guion, post, voz):
    salida = BASE / "reels" / f"{guion['id']}.mp4"
    random.seed(int(guion["id"]))
    if voz == "edge":  # cada reel puede llevar su voz en guiones.json (campo "voz")
        voz = "edge:" + guion.get("voz", VOZ_EDGE)
    lista, pista = planificar(guion, post, voz)
    plan, segundo_gancho = plan_clips(guion, lista)   # vacío si no hay "clips" en el guion o clave de Pixabay
    total = sum(e[3] for e in lista)
    n_total = int(total * FPS) + 1
    # la galaxia queda fuera: con la franja del texto encima apenas se ve y no da sensación de cambio
    orden = [e for e in ESCENAS if e != "galaxia"]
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
        volumen = f"loudnorm=I={LUFS}:TP=-1.5:LRA=11"
        if musica:
            cmd += ["-stream_loop", "-1", "-i", str(random.choice(musica)),
                    "-filter_complex",
                    f"[2:a]volume=0.12[m];[1:a][m]amix=inputs=2:duration=first:normalize=0,{volumen}[a]",
                    "-map", "0:v", "-map", "[a]"]
        else:
            cmd += ["-map", "0:v", "-map", "1:a", "-af", volumen]
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-shortest", "-movflags", "+faststart", str(salida)]
        ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)

        f_etq = NEGRITA(42)
        # franja oscura difuminada detrás del texto, para leer bien sobre el 3D
        negro = Image.new("RGB", (W, H), "#03060D")
        mascara = Image.new("L", (W, H), 0)
        dm = ImageDraw.Draw(mascara)
        estilo2 = guion.get("estilo") == 2
        if estilo2:  # sin franja: solo una sombra suave bajo el texto (el contorno negro hace el resto)
            for y in range(700, 1500):
                dm.line([(0, y), (W, y)], fill=int(120 * max(0, 1 - (abs(y - Y_TEXTO2) / 400) ** 2)))
        else:
            for y in range(450, 1500):
                dist = abs(y - 950) / 520
                # con clips reales (a veces muy claros) la franja es más opaca para que el texto se lea siempre
                dm.line([(0, y), (W, y)], fill=int((215 if plan else 170) * max(0, 1 - dist ** 2)))
        n, seg_actual, fondo, k_seg = 0, None, None, 0
        for n_trozo, (seg, etiqueta, texto, dur, es_gancho, tiempos) in enumerate(lista):
            nuevo = plan.get(n_trozo)
            # clip real nuevo, o escena 3D nueva en cada bloque (o si aún no hay fondo porque faltó el clip)
            if nuevo or fondo is None or (seg != seg_actual and not plan):
                if fondo:
                    fondo.cerrar()
                fondo = Fondo(nuevo or orden[seg % len(orden)])
            if seg != seg_actual:
                seg_actual, k_seg = seg, 0
            if estilo2:
                capa = capa_texto2(texto, activa=0 if tiempos else None)
                y0, x0 = Y_TEXTO2 - capa.height // 2, IZQ - 20
            else:
                capa = capa_texto(texto, 104 if es_gancho else 96, resaltar=not es_gancho,
                                  titulo=etiqueta.split("·")[-1])
                y0, x0 = (Y_TEXTO if es_gancho else max(Y_TEXTO, 900 - capa.height // 2)), IZQ - 10
            capas = {}
            for k in range(max(1, round(dur * FPS))):
                if n >= n_total:
                    break
                if tiempos:  # karaoke: se ilumina la palabra que se está diciendo
                    activa = max(j for j, t0 in enumerate(tiempos) if t0 <= k / FPS + 0.03) \
                        if tiempos[0] <= k / FPS + 0.03 else 0
                    if activa not in capas:
                        capas[activa] = capa_texto2(texto, activa) if estilo2 else \
                            capa_texto(texto, 96, titulo=etiqueta.split("·")[-1], activa=activa)
                    capa = capas[activa]
                if es_gancho and segundo_gancho and k == round(dur * FPS / 2):  # corte a mitad del gancho
                    fondo.cerrar()
                    fondo = Fondo(segundo_gancho)
                img = fondo.siguiente()
                # zoom: lento y continuo dentro del bloque + golpe al cambiar de bloque
                # + golpe pequeño con cada subtítulo nuevo (y a mitad del gancho)
                z = 1 + 0.05 * min(1, k_seg / (FPS * 6))
                if k_seg < PUNCH:
                    z += 0.10 * (1 - k_seg / PUNCH) ** 2
                else:
                    k_golpe = k - round(dur * FPS / 2) if es_gancho else k
                    if 0 <= k_golpe < MINI_PUNCH:
                        z += 0.09 * (1 - k_golpe / MINI_PUNCH) ** 2
                if n_trozo % 2 and not plan:  # fondo 3D en espejo en subtítulos alternos: se lee como un corte
                    img = img.transpose(Image.FLIP_LEFT_RIGHT)
                cw, ch = int(W / z), int(H / z)
                img = img.crop(((W - cw) // 2, (H - ch) // 2, (W + cw) // 2, (H + ch) // 2)).resize((W, H))
                if k_seg < PUNCH:
                    if k_seg < 2 and seg > 0:  # destello solo en los cambios, no al empezar
                        img = Image.blend(img, Image.new("RGB", (W, H), "white"), 0.35 if k_seg == 0 else 0.15)
                img.paste(negro, (0, 0), mascara)
                d = ImageDraw.Draw(img)
                if estilo2:  # sin etiquetas; la cuenta, discreta arriba
                    arriba(d, CFG["usuario"])
                else:
                    centrado(d, Y_ETIQUETA, etiqueta, f_etq, CFG["acento"])
                    centrado(d, 1400, CFG["usuario"], NEGRITA(36), CFG["suave"])
                if k < POP and not es_gancho:
                    p = (k + 1) / POP
                    # estilo 2: entra con rebote (pasa un poco de tamaño y vuelve)
                    esc = (0.7 + 0.45 * p - 0.15 * p * p) if estilo2 else 0.85 + 0.15 * p
                    c = capa.resize((int(capa.width * esc), int(capa.height * esc)))
                    c.putalpha(c.getchannel("A").point(lambda v: int(v * min(1, p * 1.4))))
                    img.paste(c, (x0 + (capa.width - c.width) // 2, y0 + (capa.height - c.height) // 2), c)
                else:
                    img.paste(capa, (x0, y0), capa)
                d.rectangle([0, 0, int(W * n / n_total), 12], fill=CFG["acento"])
                ff.stdin.write(img.tobytes())
                n += 1
                k_seg += 1
        if fondo:
            fondo.cerrar()
        ff.stdin.close()
        if ff.wait() != 0:
            sys.exit(f"ffmpeg falló con el reel {guion['id']}")

    portada(guion, plan.get(0), salida.with_name(f"{guion['id']}_portada.jpg"))
    # el guion puede traer su propio texto (si el reel cuenta algo distinto del carrusel)
    texto = guion.get("caption", post["caption"]).strip() + "\n\n" + " ".join(post["hashtags"] + ["#reels"])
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
    voz = PiperVoice.load(str(VOZ)) if "--piper" in sys.argv else "edge"
    filtro = [a for a in sys.argv[1:] if a.isdigit()]
    for g in guiones:
        if not filtro or g["id"] in filtro:
            render(g, posts[g["id"]], voz)
