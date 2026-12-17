"""Genera carruseles de Instagram (1080x1350) a partir de posts.json.

Uso:  python generar.py            -> genera todos los posts
      python generar.py 03         -> solo el post con id "03"
Salida: salida/<id>/01.jpg, 02.jpg ... + texto.txt (texto del post con hashtags)
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).parent
CFG = {
    "usuario": "@menteenclaro4",
    "nombre": "Mente en Claro",
    "fondo": "#0F1B2D",
    "fondo2": "#16263D",
    "texto": "#F4EDE1",
    "suave": "#9FB0C7",
    "acento": "#F2A541",
}
W, H = 1080, 1350
MARGEN = 96
FUENTES = Path("C:/Windows/Fonts")


def fuente(nombre, tam):
    return ImageFont.truetype(str(FUENTES / nombre), tam)


TITULO = lambda t: fuente("georgiab.ttf", t)
CUERPO = lambda t: fuente("segoeui.ttf", t)
NEGRITA = lambda t: fuente("segoeuib.ttf", t)


def partir(draw, texto, f, ancho):
    """Divide el texto en líneas que caben en `ancho` px (respeta saltos \n)."""
    lineas = []
    for parrafo in texto.split("\n"):
        actual = ""
        for palabra in parrafo.split():
            prueba = f"{actual} {palabra}".strip()
            if draw.textlength(prueba, font=f) <= ancho:
                actual = prueba
            else:
                if actual:
                    lineas.append(actual)
                actual = palabra
        lineas.append(actual)
    return lineas


def bloque(draw, texto, f, y, color, interlineado=1.3, ancho=W - 2 * MARGEN):
    alto = int(f.size * interlineado)
    for linea in partir(draw, texto, f, ancho):
        draw.text((MARGEN, y), linea, font=f, fill=color)
        y += alto
    return y


def ajustar(draw, texto, nombre_fuente, tam_max, tam_min, alto_max, interlineado):
    """Devuelve la mayor fuente con la que el texto cabe en alto_max."""
    for tam in range(tam_max, tam_min - 1, -2):
        f = nombre_fuente(tam)
        if len(partir(draw, texto, f, W - 2 * MARGEN)) * tam * interlineado <= alto_max:
            return f
    return nombre_fuente(tam_min)


def lienzo():
    img = Image.new("RGB", (W, H), CFG["fondo"])
    d = ImageDraw.Draw(img)
    # degradado suave vertical
    a = tuple(int(CFG["fondo"][i:i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(CFG["fondo2"][i:i + 2], 16) for i in (1, 3, 5))
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3)))
    return img, d


def pie(d, n, total):
    d.text((MARGEN, H - 110), CFG["usuario"], font=NEGRITA(30), fill=CFG["suave"])
    pag = f"{n}/{total}"
    d.text((W - MARGEN - d.textlength(pag, font=CUERPO(30)), H - 110), pag, font=CUERPO(30), fill=CFG["suave"])


def portada(post, total):
    img, d = lienzo()
    d.rectangle([MARGEN, 200, MARGEN + 120, 212], fill=CFG["acento"])
    d.text((MARGEN, 240), post["etiqueta"].upper(), font=NEGRITA(34), fill=CFG["acento"])
    f = ajustar(d, post["titulo"], TITULO, 104, 64, 640, 1.15)
    y = bloque(d, comillas(post["titulo"]), f, 320, CFG["texto"], 1.15)
    if post.get("subtitulo"):
        bloque(d, comillas(post["subtitulo"]), CUERPO(42), y + 40, CFG["suave"], 1.35)
    d.text((W - MARGEN - d.textlength("Desliza →", font=NEGRITA(36)), H - 200), "Desliza →",
           font=NEGRITA(36), fill=CFG["acento"])
    pie(d, 1, total)
    return img


def comillas(texto):
    """Cambia "..." por «...»."""
    partes = texto.split('"')
    return "".join(p + ("«" if i % 2 == 0 else "»") for i, p in enumerate(partes[:-1])) + partes[-1]


def contenido(slide, n, total):
    img, d = lienzo()
    titulo, texto = comillas(slide["titulo"]), comillas(slide["texto"])
    ancho = W - 2 * MARGEN
    alto_num = 150 if slide.get("num") else 0
    f_tit = ajustar(d, titulo, TITULO, 72, 48, 300, 1.2)
    alto_tit = len(partir(d, titulo, f_tit, ancho)) * int(f_tit.size * 1.2)
    disponible = H - 380 - alto_num - alto_tit - 80
    f_txt = ajustar(d, texto, CUERPO, 46, 32, disponible, 1.4)
    alto_txt = len(partir(d, texto, f_txt, ancho)) * int(f_txt.size * 1.4)
    # centrar el bloque en vertical (entre 150 y H-170)
    y = max(150, 150 + (H - 320 - (alto_num + alto_tit + 80 + alto_txt)) // 2)
    if slide.get("num"):
        d.text((MARGEN, y - 20), slide["num"], font=TITULO(120), fill=CFG["acento"])
        y += alto_num
    y = bloque(d, titulo, f_tit, y, CFG["texto"], 1.2)
    d.rectangle([MARGEN, y + 30, MARGEN + 80, y + 38], fill=CFG["acento"])
    bloque(d, texto, f_txt, y + 80, CFG["texto"], 1.4)
    pie(d, n, total)
    return img


def cierre(post, total):
    img, d = lienzo()
    y = 260
    d.text((MARGEN, y), "En resumen", font=NEGRITA(36), fill=CFG["acento"])
    resumen = comillas(post["resumen"])
    f = ajustar(d, resumen, TITULO, 68, 46, 420, 1.25)
    y = bloque(d, resumen, f, y + 70, CFG["texto"], 1.25) + 70
    for txt in ("Guárdalo para no olvidarlo",
                "Envíaselo a quien le sirva",
                f"Sigue a {CFG['usuario']} para más"):
        d.rounded_rectangle([MARGEN, y, W - MARGEN, y + 104], radius=24, fill="#1E3150")
        d.text((MARGEN + 40, y + 28), txt, font=NEGRITA(40), fill=CFG["texto"])
        y += 128
    pie(d, total, total)
    return img


def perfil():
    img = Image.new("RGB", (1080, 1080), CFG["fondo"])
    d = ImageDraw.Draw(img)
    d.ellipse([140, 140, 940, 940], outline=CFG["acento"], width=28)
    f = TITULO(330)
    t = "MC"
    d.text(((1080 - d.textlength(t, font=f)) / 2, 330), t, font=f, fill=CFG["texto"])
    return img


def generar(post):
    total = len(post["slides"]) + 2
    carpeta = BASE / "salida" / post["id"]
    carpeta.mkdir(parents=True, exist_ok=True)
    imagenes = [portada(post, total)]
    imagenes += [contenido(s, i + 2, total) for i, s in enumerate(post["slides"])]
    imagenes.append(cierre(post, total))
    for i, im in enumerate(imagenes, 1):
        im.save(carpeta / f"{i:02d}.jpg", quality=92)  # la API de Instagram solo acepta JPG
    texto = post["caption"].strip() + "\n\n" + " ".join(post["hashtags"])
    (carpeta / "texto.txt").write_text(texto, encoding="utf-8")
    print(f"OK {post['id']}: {len(imagenes)} diapositivas -> {carpeta}")


if __name__ == "__main__":
    posts = []
    for archivo in sorted(BASE.glob("posts*.json")):  # posts.json, posts_lote2.json, ...
        posts += json.loads(archivo.read_text(encoding="utf-8-sig"))
    (BASE / "salida").mkdir(exist_ok=True)
    perfil().save(BASE / "salida" / "perfil.png")
    filtro = sys.argv[1:]
    for p in posts:
        if not filtro or p["id"] in filtro:
            generar(p)
