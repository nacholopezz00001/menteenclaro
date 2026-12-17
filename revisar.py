"""Revisa reels para poder "verlos", "oírlos" y compararlos sin abrirlos.

Uso (con el python del entorno de voz):
    revisar.py 01 02          -> revisa reels/01.mp4 y reels/02.mp4 y los compara
    revisar.py ruta/video.mp4 -> revisa cualquier vídeo (sin guion)

Por cada vídeo deja en revision/:
    <id>_hoja.jpg     un fotograma por segundo con su tiempo (para verlo)
    <id>_grafica.png  forma de onda, espectrograma y movimiento de imagen
    <id>.json         todas las cifras
y escribe un resumen en pantalla con avisos de lo que conviene arreglar.
"""
import difflib
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
SALIDA = BASE / "revision"
FFMPEG = shutil.which("ffmpeg") or next(
    (str(p) for p in Path.home().glob("AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg*/*/bin/ffmpeg.exe")), "ffmpeg")
FFPROBE = str(Path(FFMPEG).with_name("ffprobe.exe")) if FFMPEG.endswith(".exe") else "ffprobe"
TASA = 16000

# objetivos para reels (referencias habituales de Instagram/TikTok)
OBJ_LUFS = (-16.0, -12.0)     # sonoridad integrada
OBJ_PICO = -1.0               # pico verdadero máximo en dBTP
OBJ_PALABRAS_S = (2.6, 3.8)   # ritmo de voz rápido pero entendible
OBJ_CAMBIO_S = 2.5            # algo debe cambiar en pantalla al menos cada ~2.5 s


def info(video):
    r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate",
                        "-of", "json", str(video)], capture_output=True, text=True)
    d = json.loads(r.stdout)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    num, den = v["r_frame_rate"].split("/")
    return float(d["format"]["duration"]), v["width"], v["height"], float(num) / float(den)


def audio(video):
    r = subprocess.run([FFMPEG, "-v", "error", "-i", str(video), "-f", "f32le", "-ac", "1", "-ar", str(TASA), "-"],
                       capture_output=True)
    return np.frombuffer(r.stdout, dtype=np.float32)


def sonoridad(video):
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(video), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True, errors="replace")
    resumen = r.stderr[r.stderr.rfind("Summary:"):]
    lufs = re.search(r"I:\s+(-?[\d.]+) LUFS", resumen)
    pico = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", resumen)
    return (float(lufs.group(1)) if lufs else None,
            float(pico.group(1)) if pico and pico.group(1) != "-inf" else None)


def silencios(a, umbral_db=-40, minimo=0.35):
    ventana = int(TASA * 0.02)
    n = len(a) // ventana
    rms = np.sqrt(np.mean(a[:n * ventana].reshape(n, ventana) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    callado = db < umbral_db
    huecos, ini = [], None
    for i, c in enumerate(list(callado) + [False]):
        if c and ini is None:
            ini = i
        elif not c and ini is not None:
            if (i - ini) * 0.02 >= minimo:
                huecos.append((round(ini * 0.02, 2), round(i * 0.02, 2)))
            ini = None
    return huecos


def movimiento(video):
    """Diferencia media entre fotogramas seguidos (0-255) a baja resolución."""
    w, h = 72, 128
    r = subprocess.run([FFMPEG, "-v", "error", "-i", str(video), "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                       capture_output=True)
    f = np.frombuffer(r.stdout, dtype=np.uint8)
    f = f[: len(f) // (w * h) * w * h].reshape(-1, h, w).astype(np.float32)
    return np.abs(np.diff(f, axis=0)).mean(axis=(1, 2)), f


def cortes(dif, fps):
    """Momentos de cambio fuerte (picos claramente por encima del movimiento normal)."""
    base = np.median(dif) + 1e-6
    umbral = max(base * 4, 6.0)
    picos, ultimo = [], -999
    for i, d in enumerate(dif):
        if d > umbral and i - ultimo > fps * 0.3:
            picos.append(round((i + 1) / fps, 2))
            ultimo = i
    return picos


def hoja(video, dur, destino):
    w, h = 180, 320
    r = subprocess.run([FFMPEG, "-v", "error", "-i", str(video), "-vf", f"fps=1,scale={w}:{h}", "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-"], capture_output=True)
    f = np.frombuffer(r.stdout, dtype=np.uint8)
    f = f[: len(f) // (w * h * 3) * w * h * 3].reshape(-1, h, w, 3)
    cols = 8
    filas = -(-len(f) // cols)
    lienzo = Image.new("RGB", (cols * w, filas * (h + 22)), (20, 20, 20))
    d = ImageDraw.Draw(lienzo)
    fuente = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 16)
    for i, img in enumerate(f):
        x, y = (i % cols) * w, (i // cols) * (h + 22)
        lienzo.paste(Image.fromarray(img), (x, y + 22))
        d.text((x + 4, y + 1), f"{i}s", fill=(255, 200, 80), font=fuente)
    lienzo.save(destino, quality=85)


def grafica(a, dif, fps, cortes_t, huecos, destino, titulo):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import librosa
    import librosa.display
    plt.style.use("dark_background")
    fig, ax = plt.subplots(3, 1, figsize=(14, 8), sharex=True, gridspec_kw={"height_ratios": [1, 2, 1]})
    t = np.arange(len(a)) / TASA
    ax[0].plot(t[::20], a[::20], lw=0.4, color="#9FB0C7")
    for i0, i1 in huecos:
        ax[0].axvspan(i0, i1, color="#ff5050", alpha=0.3)
    ax[0].set_ylabel("onda")
    mel = librosa.power_to_db(librosa.feature.melspectrogram(y=a, sr=TASA, n_mels=96, hop_length=256), ref=np.max)
    librosa.display.specshow(mel, sr=TASA, hop_length=256, x_axis="time", y_axis="mel", ax=ax[1], cmap="magma")
    ax[1].set_ylabel("espectro (Hz)")
    tm = np.arange(1, len(dif) + 1) / fps
    ax[2].plot(tm, dif, lw=0.8, color="#F2A541")
    for c in cortes_t:
        ax[2].axvline(c, color="white", lw=0.5, alpha=0.6)
    ax[2].set_ylabel("movimiento")
    ax[2].set_xlabel("segundos")
    fig.suptitle(titulo)
    fig.tight_layout()
    fig.savefig(destino, dpi=80)
    plt.close(fig)


def normal(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.findall(r"[a-zñ0-9]+", s)


_modelo = None


def transcribir(a):
    global _modelo
    from faster_whisper import WhisperModel
    if _modelo is None:
        _modelo = WhisperModel("small", device="cpu", compute_type="int8")
    segs, _ = _modelo.transcribe(a, language="es", word_timestamps=True, vad_filter=False, beam_size=5)
    palabras = []
    for s in segs:
        for w in s.words or []:
            palabras.append({"p": w.word.strip(), "ini": round(w.start, 2), "fin": round(w.end, 2), "prob": round(w.probability, 2)})
    return palabras


def guion_de(id_):
    ruta = BASE / "guiones.json"
    if not ruta.exists():
        return None
    for g in json.loads(ruta.read_text(encoding="utf-8-sig")):
        if g.get("id") == id_:
            return g
    return None


def revisar(objetivo):
    video = Path(objetivo) if objetivo.lower().endswith(".mp4") else BASE / "reels" / f"{objetivo}.mp4"
    id_ = video.stem
    SALIDA.mkdir(exist_ok=True)
    dur, ancho, alto, fps = info(video)
    a = audio(video)
    lufs, pico = sonoridad(video)
    huecos = silencios(a)
    dif, _ = movimiento(video)
    cortes_t = cortes(dif, fps)
    hoja(video, dur, SALIDA / f"{id_}_hoja.jpg")
    grafica(a, dif, fps, cortes_t, huecos, SALIDA / f"{id_}_grafica.png", f"Reel {id_}")
    palabras = transcribir(a)

    r = {"id": id_, "duracion": round(dur, 1), "resolucion": f"{ancho}x{alto}", "fps": round(fps, 2),
         "lufs": lufs, "pico_db": pico, "silencios": huecos, "cortes": cortes_t,
         "movimiento_medio": round(float(dif.mean()), 2),
         "movimiento_primer_segundo": round(float(dif[: int(fps)].mean()), 2)}
    if palabras:
        hablado = palabras[-1]["fin"] - palabras[0]["ini"]
        r["voz_empieza"] = palabras[0]["ini"]
        r["palabras_por_segundo"] = round(len(palabras) / max(hablado, 0.1), 2)
        r["transcripcion"] = " ".join(p["p"] for p in palabras)
        r["palabras_dudosas"] = [p for p in palabras if p["prob"] < 0.5]
    g = guion_de(id_)
    if g and palabras:
        esperado = normal(" ".join([g["gancho"]] + [b["voz"] for b in g["bloques"]] + [g["cierre"]]))
        oido = normal(r["transcripcion"])
        m = difflib.SequenceMatcher(None, esperado, oido)
        r["parecido_con_guion"] = round(m.ratio() * 100, 1)
        r["diferencias"] = [f"guion «{' '.join(esperado[i1:i2])}» -> oído «{' '.join(oido[j1:j2])}»"
                            for op, i1, i2, j1, j2 in m.get_opcodes()
                            if op != "equal" and not all(x.isdigit() for x in oido[j1:j2] or ["x"])][:15]
        r["voz"] = g.get("voz")

    # huecos sin cambios visuales
    marcas = [0.0] + cortes_t + [dur]
    r["mayor_tramo_sin_cambio"] = round(max(b - a_ for a_, b in zip(marcas, marcas[1:])), 2)
    r["avisos"] = avisos(r)
    (SALIDA / f"{id_}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    return r


def avisos(r):
    av = []
    if r["lufs"] is not None and not (OBJ_LUFS[0] <= r["lufs"] <= OBJ_LUFS[1]):
        av.append(f"sonoridad {r['lufs']} LUFS (objetivo {OBJ_LUFS[0]} a {OBJ_LUFS[1]})")
    if r["pico_db"] is not None and r["pico_db"] > OBJ_PICO:
        av.append(f"pico {r['pico_db']} dB, puede saturar (máx {OBJ_PICO})")
    if r.get("voz_empieza", 0) > 0.6:
        av.append(f"la voz tarda {r['voz_empieza']} s en empezar: el gancho debe sonar ya")
    pps = r.get("palabras_por_segundo")
    if pps and not (OBJ_PALABRAS_S[0] <= pps <= OBJ_PALABRAS_S[1]):
        av.append(f"ritmo de voz {pps} palabras/s (objetivo {OBJ_PALABRAS_S[0]}-{OBJ_PALABRAS_S[1]})")
    largos = [h for h in r["silencios"] if h[1] - h[0] > 0.7 and h[1] < r["duracion"] - 0.5]
    if largos:
        av.append(f"silencios largos en {largos}")
    if r["mayor_tramo_sin_cambio"] > OBJ_CAMBIO_S:
        av.append(f"{r['mayor_tramo_sin_cambio']} s seguidos sin cambio visual fuerte")
    if r.get("parecido_con_guion") is not None and r["parecido_con_guion"] < 90:
        av.append(f"Whisper solo entiende el {r['parecido_con_guion']}% del guion: revisar pronunciación")
    return av


def resumen(r):
    print(f"\n=== Reel {r['id']} ({r.get('voz') or 'sin guion'}) ===")
    for k in ("duracion", "lufs", "pico_db", "voz_empieza", "palabras_por_segundo", "parecido_con_guion",
              "movimiento_medio", "movimiento_primer_segundo", "mayor_tramo_sin_cambio"):
        if k in r:
            print(f"  {k}: {r[k]}")
    print(f"  cortes: {len(r['cortes'])} ({len(r['cortes']) / r['duracion'] * 10:.1f} cada 10 s)")
    for d in r.get("diferencias", [])[:8]:
        print(f"  dif: {d}")
    for a in r["avisos"] or ["sin avisos"]:
        print(f"  AVISO: {a}" if r["avisos"] else f"  {a}")


def comparar(rs):
    claves = ["duracion", "lufs", "voz_empieza", "palabras_por_segundo", "parecido_con_guion",
              "movimiento_medio", "mayor_tramo_sin_cambio"]
    print("\n=== Comparación ===")
    print("  " + "".ljust(24) + "".join(r["id"].rjust(10) for r in rs))
    for k in claves:
        print("  " + k.ljust(24) + "".join(str(r.get(k, "-")).rjust(10) for r in rs))
    print("  " + "avisos".ljust(24) + "".join(str(len(r["avisos"])).rjust(10) for r in rs))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    objetivos = sys.argv[1:] or ["01"]
    rs = []
    for o in objetivos:
        r = revisar(o)
        resumen(r)
        rs.append(r)
    if len(rs) > 1:
        comparar(rs)
