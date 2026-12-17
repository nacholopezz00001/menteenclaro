"""Convierte cada post de posts*.json en un reel vertical (1080x1920, MP4).

Uso:  python reels.py          -> todos
      python reels.py 03 05    -> solo esos
Salida: reels/<id>.mp4 + reels/<id>.txt (texto del reel)
Necesita ffmpeg (gratis). Música: pon un .mp3 libre de derechos en musica/ y se usará.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from generar import BASE, CFG, CUERPO, NEGRITA, TITULO, comillas, partir
from PIL import Image, ImageDraw

W, H = 1080, 1920
IZQ, DER = 90, 170            # margen derecho mayor: ahí van los botones de Instagram
ARRIBA, ABAJO = 330, 1480     # zona segura (arriba el nombre, abajo el texto del post)
ANCHO = W - IZQ - DER
FUNDIDO = 0.4

FFMPEG = shutil.which("ffmpeg") or next(
    (str(p) for p in Path.home().glob("AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg*/*/bin/ffmpeg.exe")), "ffmpeg")


def fondo():
    img = Image.new("RGB", (W, H), CFG["fondo"])
    d = ImageDraw.Draw(img)
    a = tuple(int(CFG["fondo"][i:i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(CFG["fondo2"][i:i + 2], 16) for i in (1, 3, 5))
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3)))
    d.text((IZQ, ABAJO + 60), CFG["usuario"], font=NEGRITA(34), fill=CFG["suave"])
    return img, d


def medir(d, texto, f, inter):
    return len(partir(d, texto, f, ANCHO)) * int(f.size * inter)


def encajar(d, texto, fuente, tmax, tmin, alto, inter):
    for t in range(tmax, tmin - 1, -2):
        if medir(d, texto, fuente(t), inter) <= alto:
            return fuente(t)
    return fuente(tmin)


def escribir(d, texto, f, y, color, inter):
    for linea in partir(d, texto, f, ANCHO):
        d.text((IZQ, y), linea, font=f, fill=color)
        y += int(f.size * inter)
    return y


def bloques(d, partes):
    """partes: lista de (texto, fuente, color, interlineado, espacio_despues). Centra en vertical."""
    total = sum((9 if t == "—" else medir(d, t, f, i)) + e for t, f, c, i, e in partes)
    y = ARRIBA + max(0, (ABAJO - ARRIBA - total) // 2)
    for t, f, c, i, e in partes:
        if t == "—":
            d.rectangle([IZQ, y, IZQ + 90, y + 9], fill=CFG["acento"])
            y += 9 + e
        else:
            y = escribir(d, t, f, y, c, i) + e


def resumir(texto, maximo=150):
    """Primera(s) frase(s) del primer párrafo, sin pasar de `maximo` caracteres."""
    parrafo = texto.split("\n")[0]
    frases = re.split(r"(?<=[.!?»])\s+", parrafo)
    salida = ""
    for fr in frases:
        if len(salida) + len(fr) > maximo and salida:
            break
        salida = f"{salida} {fr}".strip()
    return salida


def escena_gancho(post):
    img, d = fondo()
    titulo = comillas(post["titulo"])
    f = encajar(d, titulo, TITULO, 110, 70, 700, 1.12)
    bloques(d, [(post["etiqueta"].upper(), NEGRITA(40), CFG["acento"], 1.2, 40),
                (titulo, f, CFG["texto"], 1.12, 50),
                ("Quédate hasta el final", CUERPO(44), CFG["suave"], 1.3, 0)])
    return img


def escena_idea(slide, n, total):
    img, d = fondo()
    titulo = comillas(slide["titulo"])
    texto = comillas(resumir(slide["texto"]))
    ft = encajar(d, titulo, TITULO, 84, 56, 330, 1.15)
    fx = encajar(d, texto, CUERPO, 52, 38, 520, 1.38)
    partes = [(f"{n}/{total}", NEGRITA(40), CFG["acento"], 1.2, 30),
              (titulo, ft, CFG["texto"], 1.15, 36),
              ("—", None, None, 0, 40),
              (texto, fx, CFG["texto"], 1.38, 0)]
    bloques(d, partes)
    return img


def escena_final(post):
    img, d = fondo()
    resumen = comillas(post["resumen"])
    f = encajar(d, resumen, TITULO, 76, 52, 520, 1.22)
    bloques(d, [("En resumen", NEGRITA(40), CFG["acento"], 1.2, 40),
                (resumen, f, CFG["texto"], 1.22, 70),
                (f"Sigue a {CFG['usuario']}", NEGRITA(52), CFG["acento"], 1.2, 16),
                ("para entender mejor tu mente", CUERPO(44), CFG["suave"], 1.3, 0)])
    return img


def duracion_lectura(texto):
    return max(2.8, min(5.5, 1.0 + len(texto.split()) * 0.22))


def hacer_reel(post, carpeta_tmp, musica):
    escenas = [(escena_gancho(post), 2.4)]
    ideas = post["slides"]
    for i, s in enumerate(ideas, 1):
        escenas.append((escena_idea(s, i, len(ideas)), duracion_lectura(s["titulo"] + " " + resumir(s["texto"]))))
    escenas.append((escena_final(post), 3.5))

    entradas, filtros = [], []
    for i, (img, dur) in enumerate(escenas):
        ruta = carpeta_tmp / f"{post['id']}_{i:02d}.png"
        img.save(ruta)
        entradas += ["-loop", "1", "-t", f"{dur + FUNDIDO:.2f}", "-framerate", "30", "-i", str(ruta)]
    # encadenar con fundidos
    previo, t = "[0:v]", 0.0
    for i in range(1, len(escenas)):
        t += escenas[i - 1][1]
        salida = f"[v{i}]"
        filtros.append(f"{previo}[{i}:v]xfade=transition=fade:duration={FUNDIDO}:offset={t:.2f}{salida}")
        previo = salida
    total = sum(d for _, d in escenas) + FUNDIDO
    # barra de progreso arriba
    color = "0x" + CFG["acento"].lstrip("#")
    filtros.append(f"color=c={color}:s={W}x14:r=30:d={total:.2f}[barra]")
    filtros.append(f"{previo}[barra]overlay=x='-W+W*t/{total:.2f}':y=0:shortest=1,format=yuv420p[v]")

    n = len(escenas)
    if musica:
        entradas += ["-stream_loop", "-1", "-i", str(musica)]
        filtros.append(f"[{n}:a]volume=0.35,afade=t=out:st={total - 1.5:.2f}:d=1.5[a]")
    else:
        entradas += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
        filtros.append(f"[{n}:a]anull[a]")

    destino = BASE / "reels" / f"{post['id']}.mp4"
    cmd = [FFMPEG, "-y", "-loglevel", "error", *entradas, "-filter_complex", ";".join(filtros),
           "-map", "[v]", "-map", "[a]", "-t", f"{total:.2f}", "-r", "30",
           "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-profile:v", "high",
           "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(destino)]
    subprocess.run(cmd, check=True)

    texto = post.get("caption_reel") or post["caption"]
    (BASE / "reels" / f"{post['id']}.txt").write_text(
        texto.strip() + "\n\n" + " ".join(post["hashtags"] + ["#reels"]), encoding="utf-8")
    print(f"OK reel {post['id']}: {total:.1f} s")


if __name__ == "__main__":
    posts = []
    for archivo in sorted(BASE.glob("posts*.json")):
        posts += json.loads(archivo.read_text(encoding="utf-8-sig"))
    (BASE / "reels").mkdir(exist_ok=True)
    canciones = sorted((BASE / "musica").glob("*.mp3")) if (BASE / "musica").exists() else []
    filtro = sys.argv[1:]
    with tempfile.TemporaryDirectory() as tmp:
        for i, p in enumerate(posts):
            if not filtro or p["id"] in filtro:
                hacer_reel(p, Path(tmp), canciones[i % len(canciones)] if canciones else None)
