"""Lote de retos para «Reto en 5» con el formato aprobado (reto 04): carta suave con gancho y emoji,
la cuadrícula cae en el «¡Ya!», música movida (musica2), orden de dificultad:
  nivel 1 = diferencia de orientación (agujas, espejo, candado...) -> salta a la vista antes
  nivel 2 = color o detalle pequeño
  nivel 3 = cara con un rasgo distinto (ojos, cejas, boca): lo que de verdad cuesta

    python cuenta2/lote.py            -> cuenta2/reels/01.mp4 ... + .txt (texto) + _portada.jpg
    python cuenta2/lote.py 03 04      -> solo esos
    python cuenta2/lote.py --perfil   -> cuenta2/perfil.png (foto de perfil)
"""
import math
import sys

from PIL import Image, ImageDraw

import retos
from retos import AMARILLO, H, W, cabecera, fondo, fuente, sprite, texto_c

SALIDA = retos.BASE / "cuenta2" / "reels"

# (base, distinto, giro máximo en grados). Los relojes no se giran: girarlos cambia la hora.
N1 = [("🕛", "🕚", 0), ("🕐", "🕑", 0), ("🔒", "🔓", 12), ("⏳", "⌛", 12), ("🔍", "🔎", 12), ("🔉", "🔊", 12),
      ("🕒", "🕞", 0), ("🕗", "🕣", 0), ("🌔", "🌖", 0), ("🕓", "🕟", 0), ("🔈", "🔉", 12), ("🌓", "🌗", 0),
      ("📕", "📙", 12), ("💙", "🩵", 12)]
N2 = [("⭐", "🌟", 14), ("🙉", "🙊", 12), ("✋", "🤚", 12), ("💛", "🧡", 12), ("🐭", "🐹", 12), ("😺", "😸", 12),
      ("🙂", "😊", 12), ("😛", "😜", 12), ("🐥", "🐤", 12), ("😐", "😑", 12), ("🌝", "🌕", 12), ("😍", "🥰", 12),
      ("😡", "😠", 12), ("🍊", "🍑", 12)]
N3 = [("😀", "😃", 10), ("😗", "😙", 10), ("😦", "😧", 10), ("😟", "🙁", 10), ("😃", "😄", 10), ("😞", "😔", 10),
      ("😮", "😯", 10), ("😣", "😖", 10), ("😩", "😫", 10), ("😚", "😙", 10), ("😁", "😆", 10), ("😓", "😥", 10),
      ("😗", "😚", 10), ("😦", "😮", 10)]

# lote 2 (retos 15-28)
N1 += [("🕔", "🕠", 0), ("🕕", "🕡", 0), ("🕖", "🕢", 0), ("🕘", "🕤", 0), ("🕙", "🕥", 0), ("🌒", "🌘", 0),
       ("🔇", "🔈", 12), ("📗", "📘", 12), ("💚", "💙", 12), ("🕧", "🕜", 0), ("🔐", "🔒", 12), ("🟠", "🟡", 0),
       ("📒", "📕", 12), ("🕦", "🕚", 0)]
N2 += [("😺", "😼", 12), ("🌑", "🌚", 12), ("🤍", "🩶", 12), ("💜", "💙", 12), ("🌼", "🌻", 12), ("🌲", "🌳", 12),
       ("🌝", "🌞", 12), ("🟦", "🟪", 12), ("😸", "😹", 12), ("😶", "😐", 12), ("🌕", "🌖", 12), ("🍎", "🍅", 12),
       ("🙈", "🙊", 12), ("🟥", "🟧", 12)]
N3 += [("😌", "😔", 10), ("😏", "😒", 10), ("😪", "😥", 10), ("😬", "😁", 10), ("😤", "😠", 10), ("😅", "😄", 10),
       ("😋", "😛", 10), ("😲", "😮", 10), ("😢", "😥", 10), ("😆", "😝", 10), ("😳", "😲", 10), ("😰", "😨", 10),
       ("😒", "😑", 10), ("😁", "😀", 10)]

# (texto en pantalla, emoji, lo que dice la voz antes del «¡Ya!»)
GANCHOS = [("¿TIENES VISTA DE ÁGUILA?", "🦅", "¿Tienes vista de águila?"),
           ("¿ERES MÁS RÁPIDO QUE TUS AMIGOS?", "⚡", "¿Eres más rápido que tus amigos?"),
           ("TEST DE VISTA: 5 SEGUNDOS", "👁", "Test de vista. Cinco segundos."),
           ("¿LLEGAS AL NIVEL 3?", "🔥", "¿Llegas al nivel tres?"),
           ("SOLO PARA OJOS RÁPIDOS", "👀", "Solo para ojos rápidos."),
           ("¿TU CEREBRO ES RÁPIDO?", "🧠", "¿Tu cerebro es rápido?"),
           ("RETO DE VELOCIDAD", "⏱", "Reto de velocidad.")]

HASHTAGS = "#encuentraeldistinto #testdevista #retovisual #juegosmentales #acertijos #reto #reto_en5"


def reto(i):
    g = GANCHOS[i % len(GANCHOS)]
    niveles = []
    for k, (b, dd, giro) in enumerate((N1[i], N2[i], N3[i])):
        voz = [f"{g[2]} ¡Ya!", "Nivel dos. ¡Ya!", "Último nivel. ¡Ya!"][k]
        cols, filas = [(8, 11), (8, 11), (9, 12)][k]
        niveles.append({"base": b, "distinto": dd, "voz": voz, "cols": cols, "filas": filas, "giro": giro})
    num = i + 1
    return {
        "id": f"{num:02d}", "num": num, "rapido": True, "suave": True, "musica": 2,
        "gancho": g[0], "gancho_emoji": g[1], "texto_cuenta": "ENCUENTRA EL DISTINTO",
        "niveles": niveles,
        "cierre": "¿En qué nivel caíste? Comenta uno, dos o tres. Mañana, nivel imposible: síguenos.",
        "caption": (f"Reto #{num} 👀 ¿Cuántos encontraste en 5 segundos?\n\n"
                    "👇 Comenta 1, 2 o 3 (sin mentir 😏)\n"
                    "📤 Reta a un amigo a ver si te gana\n"
                    "🔥 Mañana: nivel IMPOSIBLE. Síguenos para no perdértelo\n\n" + HASHTAGS),
    }


def portada(r, destino):
    img = fondo(0.5, r["num"] % 3).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    cabecera(d)
    texto_c(d, 260, f"RETO #{r['num']}", 110, color=AMARILLO)
    em = sprite(r["gancho_emoji"], 300)
    img.alpha_composite(em, (W // 2 - em.width // 2, 440))
    d = ImageDraw.Draw(img, "RGBA")
    palabras = r["gancho"].split()
    mitad = max(1, len(palabras) // 2)
    texto_c(d, 820, " ".join(palabras[:mitad]), 130)
    texto_c(d, 980, " ".join(palabras[mitad:]), 130, color=AMARILLO)
    for j, (nom, col) in enumerate(retos.NIVELES):
        y = 1210 + j * 110
        f = fuente(64)
        s = f"NIVEL {j + 1} · {nom}"
        w = d.textlength(s, font=f)
        d.rounded_rectangle([(W - w) / 2 - 36, y, (W + w) / 2 + 36, y + 90], 45, fill=col, outline="black", width=5)
        d.text(((W - w) / 2, y + 6), s, font=f, fill="white", stroke_width=4, stroke_fill="black")
    texto_c(d, 1560, "5 SEGUNDOS POR NIVEL", 70)
    img.convert("RGB").save(destino, quality=92)


def perfil(destino):
    """Foto de perfil 1080x1080: lo importante dentro del círculo central."""
    t = 0.0
    img = fondo(t, 0).convert("RGBA").resize((1080, 1080 * 1920 // 1080)).crop((0, 420, 1080, 1500))
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([140, 140, 940, 940], fill=(255, 255, 255, 40))
    em = sprite("🦅", 420)
    img.alpha_composite(em, (540 - em.width // 2 - 120, 300))
    f = fuente(560)
    d = ImageDraw.Draw(img, "RGBA")
    d.text((700, 560), "5", font=f, fill=AMARILLO, anchor="mm", stroke_width=22, stroke_fill="black")
    img.convert("RGB").save(destino)


if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    if "--perfil" in sys.argv:
        perfil(retos.BASE / "cuenta2" / "perfil.png")
        sys.exit()
    ids = sys.argv[1:] or [f"{i + 1:02d}" for i in range(len(N1))]
    for i in range(len(N1)):
        r = reto(i)
        if r["id"] in ids:
            retos.render_rapido(r, SALIDA / f"{r['id']}.mp4")
            (SALIDA / f"{r['id']}.txt").write_text(r["caption"], encoding="utf-8")
            portada(r, SALIDA / f"{r['id']}_portada.jpg")
