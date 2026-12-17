"""Reels animados con la mascota Lumi (formato historia: gancho de «tipo de persona», razones, solución).

Reutiliza de reels.py la voz, el karaoke, los efectos de sonido y el volumen; aquí solo cambia la imagen:
escenas dibujadas con cairo en vez de clips. Cada bloque del guion elige una escena del repertorio
(ESCENAS) y le pasa sus textos.

    python animacion.py 01L 02L     -> reels/01L.mp4, reels/01L.txt, reels/01L_portada.jpg ...
    python animacion.py             -> todos los de guiones_lumi.json
"""
import json
import math
import random
import subprocess
import sys
import tempfile

import cairo
from PIL import Image, ImageDraw, ImageFont

import reels
from generar import BASE, CFG
from mascota import AZUL, CREMA, NAVY, ROSA, TINTA, _rect_redondo, lumi

W, H, FPS = reels.W, reels.H, reels.FPS
Y_SUB = 1480                  # subtítulos más abajo: el centro es para Lumi
SUELO = 1225                  # donde apoya los pies (coordenadas de escena)
ANTON = str(BASE / "fuentes" / "Anton-Regular.ttf")
AMARILLO_C = (1.0, 0.84, 0.04)


# ---------- utilidades ----------
def suave(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def aparece(ts, t0, d=0.35):
    return suave((ts - t0) / d)


def texto(ctx, s, x, y, tam, color=CREMA, borde=TINTA, alfa=1.0, escala=1.0, max_ancho=None):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(escala, escala)
    ctx.select_font_face("Arial Black", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(tam)
    ext = ctx.text_extents(s)
    if max_ancho and ext.width > max_ancho:      # encoge para que quepa
        tam *= max_ancho / ext.width
        ctx.set_font_size(tam)
        ext = ctx.text_extents(s)
    ctx.move_to(-ext.width / 2 - ext.x_bearing, ext.height / 2)
    ctx.text_path(s)
    if borde is not None:
        ctx.set_source_rgba(*borde, alfa)
        ctx.set_line_width(tam * 0.16)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke_preserve()
    ctx.set_source_rgba(*color, alfa)
    ctx.fill()
    ctx.restore()


# ---------- decorados ----------
def fondo(ctx, ts, tono=(0.10, 0.16, 0.30)):
    g = cairo.LinearGradient(0, -300, 0, H + 300)
    g.add_color_stop_rgb(0, *NAVY)
    g.add_color_stop_rgb(0.7, *tono)
    g.add_color_stop_rgb(1, *NAVY)
    ctx.set_source(g)
    ctx.rectangle(-500, -500, W + 1000, H + 1000)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.05)   # suelo
    ctx.rectangle(-500, SUELO + 10, W + 1000, H)
    ctx.fill()
    rnd = random.Random(3)               # motas que flotan
    for _ in range(40):
        x, y0, v, r = rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(10, 35), rnd.uniform(2, 5)
        ctx.set_source_rgba(1, 0.9, 0.7, 0.10)
        ctx.arc(x, (y0 - ts * v) % H, r, 0, 2 * math.pi)
        ctx.fill()


def sofa(ctx, x, y):
    ctx.set_source_rgb(0.20, 0.26, 0.45)
    _rect_redondo(ctx, x - 330, y - 260, 660, 200, 50)
    ctx.fill()
    ctx.set_source_rgb(0.25, 0.32, 0.55)
    _rect_redondo(ctx, x - 360, y - 110, 720, 150, 40)
    ctx.fill()
    for lado in (-1, 1):
        _rect_redondo(ctx, x + lado * 345 - 45, y - 190, 90, 230, 40)
        ctx.fill()
    ctx.set_source_rgb(0.12, 0.15, 0.28)
    for lado in (-1, 1):
        ctx.rectangle(x + lado * 300 - 15, y + 40, 30, 40)
        ctx.fill()


def papeles(ctx, x, y, escala, nota=None):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(escala, escala)
    for i in range(9):
        ctx.save()
        ctx.translate(math.sin(i * 1.7) * 10, -i * 34)
        ctx.rotate(math.sin(i * 2.3) * 0.05)
        ctx.set_source_rgb(0.92, 0.92, 0.88)
        ctx.rectangle(-110, -30, 220, 30)
        ctx.fill()
        ctx.set_source_rgb(0.75, 0.76, 0.72)
        ctx.rectangle(-110, -4, 220, 4)
        ctx.fill()
        ctx.restore()
    if nota:
        ctx.save()
        ctx.translate(60, -300)
        ctx.rotate(0.12)
        ctx.set_source_rgb(1.0, 0.86, 0.3)
        ctx.rectangle(-70, -55, 140, 110)
        ctx.fill()
        ctx.restore()
        texto(ctx, nota, 68, -292, 30, color=TINTA, borde=None, max_ancho=120)
    ctx.restore()


def mesa_portatil(ctx, x, y, abierto=1.0, brillo=0.0, boton=None, rotulo="ABRIR"):
    ctx.set_source_rgb(0.32, 0.22, 0.16)
    ctx.rectangle(x - 230, y, 460, 26)
    ctx.fill()
    ctx.rectangle(x - 200, y + 26, 22, 200)
    ctx.rectangle(x + 178, y + 26, 22, 200)
    ctx.fill()
    ctx.set_source_rgb(0.55, 0.58, 0.65)
    _rect_redondo(ctx, x - 150, y - 16, 300, 16, 5)
    ctx.fill()
    alto = 190 * abierto
    _rect_redondo(ctx, x - 140, y - 16 - alto, 280, alto, 10)
    ctx.fill()
    if abierto > 0.2:
        ctx.set_source_rgb(0.75 + 0.25 * brillo, 0.86 + 0.14 * brillo, 1.0)
        ctx.rectangle(x - 126, y - 4 - alto, 252, alto - 26)
        ctx.fill()
        if boton is not None:
            ctx.set_source_rgb(0.2 + 0.75 * boton, 0.65, 0.35)
            _rect_redondo(ctx, x - 110, y - 16 - alto / 2 - 30, 220, 58, 14)
            ctx.fill()
            texto(ctx, rotulo, x, y - 16 - alto / 2 - 2, 30, color=(1, 1, 1), borde=(0.1, 0.35, 0.2), max_ancho=195)


def nube(ctx, x, y, escala, alfa, ts, rayo=True):
    ctx.save()
    ctx.translate(x + math.sin(ts * 2) * 8, y)
    ctx.scale(escala, escala)
    ctx.set_source_rgba(0.42, 0.47, 0.56, alfa)
    for dx, dy, r in ((-120, 10, 80), (-30, -40, 105), (85, -10, 90), (160, 25, 60), (20, 40, 85), (-180, 40, 55)):
        ctx.arc(dx, dy, r, 0, 2 * math.pi)
        ctx.fill()
    if rayo:
        ctx.set_source_rgba(0.2, 0.22, 0.28, alfa)
        ctx.set_line_width(7)
        ctx.move_to(-110, 10)
        for i in range(14):
            ctx.line_to(-110 + i * 17, 10 + math.sin(i * 1.9 + ts * 9) * 26)
        ctx.stroke()
        ctx.set_source_rgba(1.0, 0.85, 0.2, alfa)
        ctx.move_to(30, 90)
        for px, py in ((-10, 170), (25, 165), (-5, 240), (60, 150), (25, 155)):
            ctx.line_to(px, py)
        ctx.close_path()
        ctx.fill()
    ctx.restore()


def bucle(ctx, x, y, r, ts, alfa):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(ts * 2.2)
    ctx.set_line_width(22)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for k in range(2):
        a0 = k * math.pi + 0.25
        a1 = a0 + math.pi - 0.6
        ctx.set_source_rgba(*AMARILLO_C, alfa)
        ctx.arc(0, 0, r, a0, a1)
        ctx.stroke()
        hx, hy = r * math.cos(a1), r * math.sin(a1)
        ang = a1 + math.pi / 2
        ctx.move_to(hx + 40 * math.cos(ang), hy + 40 * math.sin(ang))
        ctx.line_to(hx + 32 * math.cos(ang - 2.3), hy + 32 * math.sin(ang - 2.3))
        ctx.line_to(hx + 32 * math.cos(ang + 2.3), hy + 32 * math.sin(ang + 2.3))
        ctx.close_path()
        ctx.fill()
    ctx.restore()


def corazon(ctx, x, y, s, alfa):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.move_to(0, 30)
    ctx.curve_to(-60, -10, -35, -60, 0, -28)
    ctx.curve_to(35, -60, 60, -10, 0, 30)
    ctx.set_source_rgba(*ROSA, alfa)
    ctx.fill()
    ctx.restore()


def estrella(ctx, x, y, r, ang, alfa):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(ang)
    ctx.set_source_rgba(1.0, 0.95, 0.6, alfa)
    for k in range(8):
        a = k * math.pi / 4
        rr = r if k % 2 == 0 else r * 0.35
        ctx.line_to(rr * math.cos(a), rr * math.sin(a))
    ctx.close_path()
    ctx.fill()
    ctx.restore()


def bocadillo(ctx, x, y, s, frase):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.set_source_rgb(1, 1, 1)
    _rect_redondo(ctx, -170, -95, 340, 170, 60)
    ctx.fill()
    ctx.move_to(-60, 70)
    ctx.line_to(-110, 140)
    ctx.line_to(0, 72)
    ctx.fill()
    texto(ctx, frase, 0, -10, 92, color=(0.95, 0.55, 0.1), borde=(1, 1, 1), max_ancho=300)
    ctx.restore()


# ---------- repertorio de escenas ----------
# Cada una recibe (ctx, ts = segundos desde que empezó, p = progreso 0..1, a = parámetros del guion).
def e_sofa(ctx, ts, p, a):
    """En el sofá con el móvil; al fondo, la pila de tareas con un pósit."""
    fondo(ctx, ts, (0.18, 0.14, 0.32))
    if a.get("nota"):
        papeles(ctx, 860, SUELO, 0.95 * aparece(ts, 0.25, 0.5) + 0.001, nota=a["nota"])
    sofa(ctx, W / 2 - 60, SUELO - 20)
    pilla = 0.45 < p < 0.8
    lumi(ctx, W / 2 - 60, SUELO - 250, 1.25, ts, expr="sorprendido" if pilla else a.get("expr", "aliviado"),
         brazos="movil", mirar=(1.0, 0.0) if pilla else (0.0, 0.6), rebote=0.5)


def e_nube(ctx, ts, p, a):
    """Nube de agobio que crece; a su lado salen palabras."""
    cx = W / 2
    fondo(ctx, ts)
    if a.get("mesa", True):
        mesa_portatil(ctx, cx + 170, SUELO - 210)
    k = aparece(ts, 0.3, 0.6)
    nube(ctx, cx - 80, 640, 0.4 + 0.6 * k, k, ts)
    lumi(ctx, cx - 210, SUELO - 175, 1.2, ts, expr="preocupado", mirar=(1.0, -0.6), temblor=0.6 * suave(p * 2 - 0.6))
    for i, palabra in enumerate(a.get("palabras", [])):
        e = aparece(p, 0.3 + 0.18 * i, 0.06)
        if e > 0:
            texto(ctx, palabra, cx + 215, 560 + i * 78 + 6 * math.sin(ts * 3 + i), 44, escala=0.6 + 0.4 * e,
                  alfa=e, max_ancho=330)


def e_bucle(ctx, ts, p, a):
    """Cierra el portátil, coge el móvil: alivio... y el bucle gira."""
    cx = W / 2
    fondo(ctx, ts, (0.12, 0.20, 0.30))
    cierre = 1 - suave(p * 3)
    mesa_portatil(ctx, cx + 230, SUELO - 210, abierto=max(0.05, cierre))
    nube(ctx, cx - 80, 640, 1.0 * cierre + 0.01, cierre, ts)
    b = aparece(p, 0.45, 0.12)
    if b > 0:
        bucle(ctx, cx - 90, SUELO - 300, 270, ts, 0.85 * b)
        texto(ctx, a.get("texto", ""), cx, 600, 62, color=AMARILLO_C, alfa=b, escala=0.7 + 0.3 * b, max_ancho=850)
    lumi(ctx, cx - 90, SUELO - 175, 1.2, ts, expr=a.get("expr", "aliviado") if p > 0.2 else "preocupado",
         brazos="movil" if p > 0.2 else "abajo", mirar=(0, 0.6))


def e_crece(ctx, ts, p, a):
    """Algo que se imagina gigante: la montaña de papeles crece."""
    cx = W / 2
    fondo(ctx, ts, (0.22, 0.12, 0.22))
    crece = 0.4 + 1.5 * suave(p * 1.3)
    papeles(ctx, cx + 120, SUELO, crece)
    texto(ctx, a.get("texto", ""), cx + 120, SUELO - 340 * crece * 0.95, 40 + 18 * crece,
          alfa=aparece(p, 0.3, 0.1), max_ancho=520)
    lumi(ctx, cx - 280, SUELO - 125, 0.85, ts, expr="asustado", brazos="abrazo", mirar=(0.6, -1.0),
         temblor=0.5 * suave(p * 2 - 0.5))


def e_solucion(ctx, ts, p, a):
    """La montaña encoge; pulsa un botón en el portátil; se enciende la bombilla."""
    cx = W / 2
    fondo(ctx, ts, (0.10, 0.24, 0.24))
    encoge = 1 - suave(p * 2.5)
    if encoge > 0.02:
        papeles(ctx, cx + 260, SUELO, 0.3 + 2.0 * encoge)
    boton = aparece(p, 0.62, 0.08)
    mesa_portatil(ctx, cx + 170, SUELO - 210, brillo=boton, boton=boton, rotulo=a.get("boton", "ABRIR"))
    lumi(ctx, cx - 220, SUELO - 175, 1.2, ts, expr="feliz" if p > 0.6 else "sorprendido",
         brazos="señala" if p > 0.45 else "abajo", mirar=(1, 0), bombilla=aparece(p, 0.6, 0.15))


def e_abrazo(ctx, ts, p, a):
    """Se abraza a sí mismo; suben corazones."""
    cx = W / 2
    fondo(ctx, ts, (0.24, 0.14, 0.24))
    for i in range(9):
        t0 = i * 0.33
        if ts > t0:
            k = (ts - t0) % 3.0
            corazon(ctx, cx + math.sin(i * 2.1) * 300 + math.sin(ts * 2 + i) * 20, SUELO - 250 - k * 230,
                    0.6 + 0.3 * math.sin(i), max(0, 1 - k / 3))
    lumi(ctx, cx, SUELO - 175, 1.3, ts, expr="aliviado", brazos="abrazo", rebote=0.6)


def e_cierre(ctx, ts, p, a):
    """Saluda y pide comentar."""
    cx = W / 2
    fondo(ctx, ts, (0.14, 0.18, 0.34))
    b = aparece(ts, 0.2, 0.3)
    if b > 0:
        bocadillo(ctx, cx + 190, 700, 0.6 + 0.4 * b, a.get("bocadillo", "¡YO!"))
    lumi(ctx, cx - 120, SUELO - 175, 1.25, ts, expr="feliz", brazos="saludo", bombilla=1.0)


def e_cartel(ctx, ts, p, a):
    """Lumi señala un cartel con una frase grande (y una línea pequeña debajo)."""
    cx = W / 2
    fondo(ctx, ts, (0.12, 0.16, 0.34))
    bx, by = cx + 170, SUELO - 520
    ctx.set_source_rgb(0.32, 0.22, 0.16)
    ctx.rectangle(bx - 14, by, 28, SUELO - by)
    ctx.fill()
    e = aparece(ts, 0.1, 0.3)
    ctx.save()
    ctx.translate(bx, by)
    ctx.scale(0.4 + 0.6 * e, 0.4 + 0.6 * e)
    ctx.rotate(0.04 * math.sin(ts * 2))
    ctx.set_source_rgb(0.32, 0.22, 0.16)
    _rect_redondo(ctx, -265, -175, 530, 330, 30)
    ctx.fill()
    ctx.set_source_rgb(*CREMA)
    _rect_redondo(ctx, -248, -158, 496, 296, 22)
    ctx.fill()
    sub = a.get("sub")
    frase = a.get("texto", "")
    palabras = frase.split()
    if len(frase) > 9 and len(palabras) > 1:   # frase larga: dos líneas
        corte = min(range(1, len(palabras)), key=lambda i: abs(len(" ".join(palabras[:i])) - len(frase) / 2))
        lineas = [" ".join(palabras[:corte]), " ".join(palabras[corte:])]
    else:
        lineas = [frase]
    y0 = (-40 if sub else -10) - (len(lineas) - 1) * 42
    for i, l in enumerate(lineas):
        texto(ctx, l, 0, y0 + i * 84, 80 if len(lineas) > 1 else 96, color=TINTA, borde=None, max_ancho=450)
    if sub:
        texto(ctx, sub, 0, 95, 46, color=(0.85, 0.45, 0.05), borde=None, max_ancho=450, alfa=aparece(p, 0.35, 0.1))
    ctx.restore()
    luz = aparece(p, 0.55, 0.15) if a.get("bombilla") else 0.0
    expr = "feliz" if a.get("bombilla") and p > 0.55 else a.get("expr", "neutral")
    lumi(ctx, cx - 270, SUELO - 175, 1.1, ts, expr=expr, brazos=a.get("brazos", "señala"), mirar=(1, -0.3),
         bombilla=luz, temblor=0.4 if expr in ("preocupado", "asustado") else 0.0)


def e_piensa(ctx, ts, p, a):
    """Mira hacia arriba; un bocadillo de pensamiento con una frase."""
    cx = W / 2
    fondo(ctx, ts, (0.10, 0.12, 0.30))
    for i, (x, y, r) in enumerate(((cx - 130, SUELO - 450, 16), (cx - 75, SUELO - 490, 26))):
        e = aparece(ts, 0.1 + i * 0.12, 0.2)
        if e > 0:
            ctx.set_source_rgba(1, 1, 1, 0.92 * e)
            ctx.arc(x, y, r, 0, 2 * math.pi)
            ctx.fill()
    e = aparece(ts, 0.35, 0.3)
    if e > 0:
        ctx.save()
        ctx.translate(cx + 150, SUELO - 590 + 6 * math.sin(ts * 2))
        ctx.scale(0.55 + 0.6 * e, 0.55 + 0.6 * e)
        ctx.set_source_rgba(1, 1, 1, 0.95)
        for dx, dy, r in ((-140, 10, 95), (-50, -45, 110), (70, -40, 105), (150, 15, 90), (40, 55, 100), (-80, 60, 85)):
            ctx.arc(dx, dy, r, 0, 2 * math.pi)
            ctx.fill()
        texto(ctx, a.get("texto", ""), 0, 10, 70, color=TINTA, borde=None, max_ancho=380)
        ctx.restore()
    expr = a.get("expr", "neutral")
    lumi(ctx, cx - 210, SUELO - 175, 1.2, ts, expr=expr, mirar=(0.7, -1.0),
         temblor=0.4 if expr == "asustado" else 0.0)


def e_lluvia(ctx, ts, p, a):
    """Una nubecita le llueve encima."""
    cx = W / 2
    fondo(ctx, ts, (0.08, 0.12, 0.22))
    nx, ny = cx, SUELO - 640
    rnd = random.Random(7)
    ctx.set_line_width(6)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for _ in range(26):
        x = nx + rnd.uniform(-190, 190)
        y = ny + 60 + ((rnd.uniform(0, 600) + ts * 900) % 560)
        ctx.set_source_rgba(0.6, 0.8, 1.0, 0.7)
        ctx.move_to(x, y)
        ctx.line_to(x - 4, y + 34)
        ctx.stroke()
    nube(ctx, nx, ny, 0.95, 1.0, ts, rayo=False)
    if a.get("texto"):
        texto(ctx, a["texto"], nx, ny - 10, 50, color=CREMA, borde=(0.3, 0.33, 0.4), max_ancho=360)
    lumi(ctx, cx, SUELO - 175, 1.2, ts, expr=a.get("expr", "preocupado"), mirar=(0, 1), rebote=0.25)


def e_dos(ctx, ts, p, a):
    """Lumi frente a otro personaje (azul, o él mismo en otro momento), cada uno con su etiqueta."""
    cx = W / 2
    fondo(ctx, ts, (0.14, 0.16, 0.32))
    e2 = aparece(ts, 0.25, 0.35)
    for k in range(6):   # brillo alrededor del de la derecha
        ang = ts * 1.5 + k * math.pi / 3
        estrella(ctx, cx + 230 + 190 * math.cos(ang), SUELO - 330 + 170 * math.sin(ang), 18, ts * 3 + k, 0.8 * e2)
    lumi(ctx, cx + 230, SUELO - 160, 0.95 * (0.5 + 0.5 * e2), ts + 0.4, expr=a.get("expr_b", "feliz"),
         brazos=a.get("brazos_b", "arriba"), colores=AZUL if a.get("otro", "azul") == "azul" else None)
    lumi(ctx, cx - 230, SUELO - 160, 0.95, ts, expr=a.get("expr_a", "preocupado"), mirar=(1, -0.2),
         bombilla=aparece(p, 0.55, 0.15) if a.get("bombilla") else 0.0)
    texto(ctx, a.get("texto_a", ""), cx - 230, SUELO - 450, 48, alfa=aparece(ts, 0.0, 0.2), max_ancho=400)
    texto(ctx, a.get("texto_b", ""), cx + 230, SUELO - 450, 48, color=AMARILLO_C, alfa=e2, max_ancho=400)


def e_lista(ctx, ts, p, a):
    """Una lista que no para de crecer (con o sin marcas)."""
    cx = W / 2
    fondo(ctx, ts, (0.16, 0.14, 0.30))
    items = a.get("items", [])
    bx, by = cx + 200, SUELO - 400
    ctx.set_source_rgb(0.45, 0.30, 0.18)
    _rect_redondo(ctx, bx - 215, by - 250, 430, 510, 24)
    ctx.fill()
    ctx.set_source_rgb(*CREMA)
    _rect_redondo(ctx, bx - 195, by - 220, 390, 460, 14)
    ctx.fill()
    ctx.set_source_rgb(0.55, 0.58, 0.65)
    _rect_redondo(ctx, bx - 60, by - 270, 120, 50, 12)
    ctx.fill()
    for i, it in enumerate(items):
        e = aparece(p, 0.08 + 0.7 * i / max(1, len(items)), 0.06)
        if e <= 0:
            continue
        y = by - 170 + i * (400 / max(4, len(items)))
        ctx.set_source_rgba(*TINTA, e)
        ctx.set_line_width(5)
        ctx.rectangle(bx - 175, y - 18, 36, 36)
        ctx.stroke()
        if a.get("marcar", True):
            ctx.set_source_rgba(0.85, 0.2, 0.2, e)
            ctx.set_line_width(7)
            ctx.move_to(bx - 170, y)
            ctx.line_to(bx - 158, y + 14)
            ctx.line_to(bx - 136, y - 22)
            ctx.stroke()
        texto(ctx, it, bx + 25, y, 44, color=TINTA, borde=None, alfa=e, max_ancho=300, escala=0.7 + 0.3 * e)
    lumi(ctx, cx - 270, SUELO - 175, 1.1, ts, expr=a.get("expr", "preocupado"), mirar=(1, -0.4),
         temblor=0.5 * suave(p * 1.5 - 0.3))


def e_bateria(ctx, ts, p, a):
    """La batería de Lumi se vacía (o se llena si «llenar»)."""
    cx = W / 2
    fondo(ctx, ts, (0.12, 0.14, 0.28))
    llenar = a.get("llenar", False)
    nivel = 0.15 + 0.85 * suave(p * 1.3) if llenar else 1 - 0.88 * suave(p * 1.3)
    bx, by, bw, bh = cx + 190, SUELO - 560, 300, 150
    ctx.set_source_rgb(*CREMA)
    _rect_redondo(ctx, bx - bw / 2, by - bh / 2, bw, bh, 22)
    ctx.set_line_width(12)
    ctx.stroke()
    ctx.rectangle(bx + bw / 2 + 6, by - 30, 22, 60)
    ctx.fill()
    ctx.set_source_rgb(min(1, 0.2 + (1 - nivel) * 1.6), min(0.85, 0.15 + nivel * 0.84), 0.2)
    ctx.rectangle(bx - bw / 2 + 16, by - bh / 2 + 16, (bw - 32) * nivel, bh - 32)
    ctx.fill()
    texto(ctx, f"{round(nivel * 100)}%", bx, by + 125, 54, max_ancho=300)
    if a.get("texto"):
        texto(ctx, a["texto"], bx, by - 140, 46, color=AMARILLO_C, max_ancho=420)
    if llenar:
        expr = "feliz" if nivel > 0.6 else "neutral"
    else:
        expr = "neutral" if nivel > 0.6 else "preocupado"
    lumi(ctx, cx - 230, SUELO - 175, 1.15, ts, expr=expr, mirar=(1, -0.5), rebote=max(0.15, nivel),
         inclinar=0.0 if llenar else -0.12 * (1 - nivel))


ESCENAS = {"sofa": e_sofa, "nube": e_nube, "bucle": e_bucle, "crece": e_crece, "solucion": e_solucion,
           "abrazo": e_abrazo, "cierre": e_cierre, "cartel": e_cartel, "piensa": e_piensa, "lluvia": e_lluvia,
           "dos": e_dos, "lista": e_lista, "bateria": e_bateria}


def dibujar(ctx, spec, ts, D):
    ESCENAS[spec["tipo"]](ctx, ts, ts / max(D, 0.1), spec)


# ---------- capas de texto (PIL) ----------
def etiqueta(img, s, ts):
    if not s:
        return
    e = aparece(ts, 0.0, 0.25)
    f = ImageFont.truetype(ANTON, int(92 * (0.75 + 0.25 * e)))
    d = ImageDraw.Draw(img)
    w = d.textlength(s, font=f)
    d.text(((W - w) / 2, 250), s, font=f, fill=reels.AMARILLO, stroke_width=8, stroke_fill="black")


def render(guion, salida):
    random.seed(1)
    lista, pista = reels.planificar(guion, {"etiqueta": "Psicología"}, "edge:" + guion["voz"])
    specs = [guion["gancho_escena"]] + [b["escena"] for b in guion["bloques"]] + \
            [guion.get("cierre_escena", {"tipo": "cierre"})]
    etiquetas = ["LA PSICOLOGÍA DE…"] + [b["titulo"].upper() for b in guion["bloques"]] + \
                [guion.get("cierre_etiqueta", "¿ERES TÚ?")]
    total = sum(e[3] for e in lista)
    n_total = int(total * FPS) + 1
    dur_seg = {}
    for e in lista:
        dur_seg[e[0]] = dur_seg.get(e[0], 0) + e[3]

    with tempfile.TemporaryDirectory() as tmp:
        audio = f"{tmp}/audio.wav"
        reels.guardar_wav(pista, audio)
        ff = subprocess.Popen([reels.FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                               "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", audio,
                               "-map", "0:v", "-map", "1:a", "-af", f"loudnorm=I={reels.LUFS}:TP=-1.5:LRA=11",
                               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                               "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-shortest", "-movflags", "+faststart",
                               str(salida)], stdin=subprocess.PIPE)
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        n, seg_actual, k_seg = 0, None, 0
        for n_trozo, (seg, _etq, frase, dur, _g, tiempos) in enumerate(lista):
            if seg != seg_actual:
                seg_actual, k_seg = seg, 0
            capas = {}
            for k in range(max(1, round(dur * FPS))):
                if n >= n_total:
                    break
                ts = k_seg / FPS
                ctx = cairo.Context(surf)
                # cámara: acercamiento lento, golpe al cambiar de escena y pequeño en cada subtítulo
                z = 1.15 + 0.06 * min(1, ts / 5) + (0.12 * (1 - k_seg / reels.PUNCH) ** 2 if k_seg < reels.PUNCH else 0) \
                    + (0.035 * (1 - k / reels.MINI_PUNCH) if k < reels.MINI_PUNCH and n_trozo > 0 else 0)
                cx_cam = W / 2
                if seg == 0:   # gancho: la cámara se acerca y vuelve
                    ida = math.sin(math.pi * min(1, ts / dur_seg[0]))
                    if specs[0]["tipo"] == "sofa":   # se acerca a la pila del pósit (a la derecha)
                        z += 0.18 * ida
                        cx_cam += 60 * ida
                    else:                            # se acerca a Lumi, que está a la izquierda
                        z += 0.12 * ida
                        cx_cam -= 50 * ida
                ctx.translate(W / 2, 1270)       # el suelo queda siempre a la misma altura de pantalla
                ctx.scale(z, z)
                ctx.translate(-cx_cam, -SUELO)
                dibujar(ctx, specs[seg], ts, dur_seg[seg])
                surf.flush()
                img = Image.frombuffer("RGBA", (W, H), bytes(surf.get_data()), "raw", "BGRA", 0, 1).convert("RGB")
                if k_seg < 2 and seg > 0:
                    img = Image.blend(img, Image.new("RGB", (W, H), "white"), 0.3 if k_seg == 0 else 0.12)
                etiqueta(img, etiquetas[seg], ts)
                activa = 0
                if tiempos and tiempos[0] <= k / FPS + 0.03:
                    activa = max(j for j, t0 in enumerate(tiempos) if t0 <= k / FPS + 0.03)
                if activa not in capas:
                    capas[activa] = reels.capa_texto2(frase, activa if tiempos else None)
                capa = capas[activa]
                y0, x0 = Y_SUB - capa.height // 2, reels.IZQ - 20
                if k < reels.POP:
                    pp = (k + 1) / reels.POP
                    esc = 0.7 + 0.45 * pp - 0.15 * pp * pp
                    c = capa.resize((int(capa.width * esc), int(capa.height * esc)))
                    c.putalpha(c.getchannel("A").point(lambda v: int(v * min(1, pp * 1.4))))
                    img.paste(c, (x0 + (capa.width - c.width) // 2, y0 + (capa.height - c.height) // 2), c)
                else:
                    img.paste(capa, (x0, y0), capa)
                d = ImageDraw.Draw(img)
                reels.arriba(d, CFG["usuario"])
                d.rectangle([0, 0, int(W * n / n_total), 12], fill=CFG["acento"])
                ff.stdin.write(img.tobytes())
                n += 1
                k_seg += 1
        ff.stdin.close()
        if ff.wait() != 0:
            sys.exit("ffmpeg falló")

    # portada: escena del gancho con el título grande (la última línea en amarillo)
    ctx = cairo.Context(surf)
    ctx.translate(W / 2, 1270)
    ctx.scale(1.2, 1.2)
    ctx.translate(-W / 2, -SUELO)
    dibujar(ctx, specs[0], 2.0, 4.0)
    surf.flush()
    img = Image.frombuffer("RGBA", (W, H), bytes(surf.get_data()), "raw", "BGRA", 0, 1).convert("RGB")
    d = ImageDraw.Draw(img)
    lineas = guion["portada"]
    for i, l in enumerate(lineas):
        tam = 120
        while ImageFont.truetype(ANTON, tam).getlength(l) > W - 120:
            tam -= 6
        f = ImageFont.truetype(ANTON, tam)
        col = reels.AMARILLO if i == len(lineas) - 1 else "white"
        d.text(((W - d.textlength(l, font=f)) / 2, 230 + i * 140), l, font=f, fill=col, stroke_width=9,
               stroke_fill="black")
    reels.arriba(d, CFG["usuario"])
    img.save(salida.with_name(salida.stem + "_portada.jpg"), quality=92)
    salida.with_suffix(".txt").write_text(guion["caption"], encoding="utf-8")
    print(f"OK {salida.name}: {total:.1f} s", flush=True)


if __name__ == "__main__":
    guiones = json.loads((BASE / "guiones_lumi.json").read_text(encoding="utf-8"))
    ids = sys.argv[1:] or [g["id"] for g in guiones]
    for g in guiones:
        if g["id"] in ids:
            render(g, BASE / "reels" / f"{g['id']}.mp4")
