"""Lumi, la mascota de Mente en Claro: una judía color ámbar con una bombilla en la antena.
Dibujo vectorial con cairo (suave, sin dientes de sierra). Diseño propio.

    lumi(ctx, x, y, escala, t, expr=..., brazos=..., mirar=..., bombilla=..., temblor=...)
expr:   neutral | feliz | preocupado | aliviado | sorprendido | asustado
brazos: abajo | arriba | movil | abrazo | saludo | señala
"""
import math

import cairo

AMBAR = (0.949, 0.647, 0.255)
AMBAR_CLARO = (1.0, 0.80, 0.47)
AMBAR_OSCURO = (0.70, 0.42, 0.10)
CREMA = (0.957, 0.929, 0.882)
TINTA = (0.08, 0.10, 0.16)
ROSA = (1.0, 0.45, 0.55)
NAVY = (0.059, 0.106, 0.176)
AZUL = ((0.45, 0.70, 1.0), (0.70, 0.86, 1.0), (0.18, 0.38, 0.72))   # paleta del «otro» personaje


def _elipse(ctx, x, y, rx, ry):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(rx, ry)
    ctx.arc(0, 0, 1, 0, 2 * math.pi)
    ctx.restore()


def _linea(ctx, puntos, ancho, color):
    ctx.set_line_width(ancho)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_source_rgb(*color)
    ctx.move_to(*puntos[0])
    if len(puntos) == 3:
        ctx.curve_to(*puntos[1], *puntos[1], *puntos[2])
    else:
        for p in puntos[1:]:
            ctx.line_to(*p)
    ctx.stroke()


def movil(ctx, x, y, s=1.0, brillo=1.0, angulo=0.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(angulo)
    ctx.scale(s, s)
    if brillo > 0:  # resplandor azul de la pantalla
        g = cairo.RadialGradient(0, 0, 5, 0, 0, 90)
        g.add_color_stop_rgba(0, 0.5, 0.8, 1.0, 0.45 * brillo)
        g.add_color_stop_rgba(1, 0.5, 0.8, 1.0, 0)
        ctx.set_source(g)
        ctx.arc(0, 0, 90, 0, 2 * math.pi)
        ctx.fill()
    _rect_redondo(ctx, -22, -38, 44, 76, 9)
    ctx.set_source_rgb(*TINTA)
    ctx.fill()
    _rect_redondo(ctx, -18, -32, 36, 62, 6)
    ctx.set_source_rgb(0.55 + 0.2 * brillo, 0.8, 1.0)
    ctx.fill()
    ctx.restore()


def _rect_redondo(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def lumi(ctx, x, y, s, t, expr="neutral", brazos="abajo", mirar=(0.0, 0.0), bombilla=0.0,
         temblor=0.0, rebote=1.0, inclinar=0.0, colores=None):
    A, AC, AO = colores or (AMBAR, AMBAR_CLARO, AMBAR_OSCURO)
    ctx.save()
    ctx.translate(x + temblor * 6 * math.sin(t * 70), y)
    ctx.scale(s, s)
    bob = math.sin(t * 2 * math.pi * 0.9) * 7 * rebote
    estira = 1 + 0.025 * math.sin(t * 2 * math.pi * 0.9) * rebote

    # sombra
    ctx.set_source_rgba(0, 0, 0, 0.28)
    _elipse(ctx, 0, 168, 95 - bob, 15)
    ctx.fill()

    # piernas y pies
    for lado in (-1, 1):
        _linea(ctx, [(lado * 38, 95), (lado * 42, 158)], 16, AO)
        ctx.set_source_rgb(*AO)
        _elipse(ctx, lado * 50, 162, 22, 11)
        ctx.fill()

    ctx.translate(0, bob)
    ctx.rotate(inclinar)

    # brazo trasero (va detrás del cuerpo en algunas poses)
    def brazo(lado, pose):
        hombro = (lado * 100, 10)
        if pose == "abajo":
            pts = [hombro, (lado * 135, 45), (lado * 128, 95)]
        elif pose == "arriba":
            pts = [hombro, (lado * 150, -40), (lado * 158, -110)]
        elif pose == "saludo":
            a = math.sin(t * 9) * 0.35
            pts = [hombro, (lado * 150, -30), (lado * (150 + 40 * math.sin(a)), -110 + 30 * a)]
        elif pose == "señala":
            pts = [hombro, (lado * 160, -5), (lado * 215, -25)]
        elif pose == "movil":
            pts = [hombro, (lado * 130, 95), (lado * 55, 100)]
        elif pose == "abrazo":
            pts = [hombro, (lado * 60, 80), (-lado * 55, 40)]
        else:
            pts = [hombro, (lado * 130, 50), (lado * 125, 95)]
        _linea(ctx, pts, 17, AO)
        ctx.set_source_rgb(*AO)
        ctx.arc(*pts[-1], 13, 0, 2 * math.pi)
        ctx.fill()
        return pts[-1]

    poses = {"abajo": ("abajo", "abajo"), "arriba": ("arriba", "arriba"), "movil": ("abajo", "movil"),
             "abrazo": ("abrazo", "abrazo"), "saludo": ("abajo", "saludo"), "señala": ("abajo", "señala")}
    izq, der = poses.get(brazos, ("abajo", "abajo"))
    delante = brazos in ("movil", "abrazo")
    if not delante:
        brazo(-1, izq)
        brazo(1, der)

    # antena con bombilla
    _linea(ctx, [(0, -118), (18, -150), (14, -178)], 7, AO)
    if bombilla > 0:
        g = cairo.RadialGradient(14, -195, 4, 14, -195, 110)
        g.add_color_stop_rgba(0, 1.0, 0.95, 0.55, 0.85 * bombilla)
        g.add_color_stop_rgba(1, 1.0, 0.95, 0.55, 0)
        ctx.set_source(g)
        ctx.arc(14, -195, 110, 0, 2 * math.pi)
        ctx.fill()
    ctx.set_source_rgb(*(CREMA if bombilla < 0.5 else (1.0, 0.96, 0.6)))
    ctx.arc(14, -195, 19, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgb(*AO)
    ctx.rectangle(5, -180, 18, 9)
    ctx.fill()

    # cuerpo (judía): degradado de claro a ámbar y borde oscuro
    ctx.save()
    ctx.scale(1 / estira, estira)
    ctx.move_to(0, -128)
    ctx.curve_to(80, -128, 118, -70, 112, 10)
    ctx.curve_to(108, 85, 70, 118, 0, 118)
    ctx.curve_to(-70, 118, -108, 85, -112, 10)
    ctx.curve_to(-118, -70, -80, -128, 0, -128)
    ctx.close_path()
    ctx.restore()
    g = cairo.LinearGradient(0, -128, 0, 118)
    g.add_color_stop_rgb(0, *AC)
    g.add_color_stop_rgb(1, *A)
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgb(*AO)
    ctx.set_line_width(6)
    ctx.stroke()
    # brillo
    ctx.set_source_rgba(1, 1, 1, 0.35)
    _elipse(ctx, -55, -80, 22, 13)
    ctx.fill()

    # mejillas
    ctx.set_source_rgba(*ROSA, 0.38)
    for lado in (-1, 1):
        _elipse(ctx, lado * 68, 22, 20, 12)
        ctx.fill()

    # ojos
    parpadeo = (t % 3.3) < 0.11
    mx, my = mirar
    for lado in (-1, 1):
        ox, oy = lado * 40, -22
        if expr in ("feliz", "aliviado") or parpadeo:
            # ojos cerrados: arco hacia arriba (feliz) o línea (parpadeo)
            ctx.set_line_width(7)
            ctx.set_source_rgb(*TINTA)
            if parpadeo and expr not in ("feliz", "aliviado"):
                ctx.move_to(ox - 18, oy)
                ctx.line_to(ox + 18, oy)
            else:
                ctx.arc_negative(ox, oy + 8, 17, -0.2, math.pi + 0.2)
            ctx.stroke()
            continue
        rx, ry = (27, 34) if expr in ("sorprendido", "asustado") else (23, 29)
        ctx.set_source_rgb(1, 1, 1)
        _elipse(ctx, ox, oy, rx, ry)
        ctx.fill_preserve()
        ctx.set_source_rgb(*TINTA)
        ctx.set_line_width(4)
        ctx.stroke()
        pr = 8 if expr in ("sorprendido", "asustado") else 12
        ctx.set_source_rgb(*TINTA)
        ctx.arc(ox + mx * 9, oy + 4 + my * 9, pr, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgb(1, 1, 1)
        ctx.arc(ox + mx * 9 + 4, oy + my * 9 - 1, 3.5, 0, 2 * math.pi)
        ctx.fill()

    # cejas
    if expr in ("preocupado", "asustado"):
        for lado in (-1, 1):
            _linea(ctx, [(lado * 60, -58), (lado * 22, -72)], 7, TINTA)  # extremo interior alto: preocupación
    elif expr == "sorprendido":
        for lado in (-1, 1):
            _linea(ctx, [(lado * 58, -72), (lado * 40, -80), (lado * 22, -72)], 6, TINTA)

    # boca
    if expr == "feliz":
        ctx.set_source_rgb(*TINTA)
        ctx.move_to(-30, 35)
        ctx.curve_to(-20, 72, 20, 72, 30, 35)
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgb(*ROSA)
        _elipse(ctx, 0, 55, 13, 7)
        ctx.fill()
    elif expr == "aliviado":
        _linea(ctx, [(-24, 40), (0, 56), (24, 40)], 7, TINTA)
    elif expr in ("sorprendido", "asustado"):
        ctx.set_source_rgb(*TINTA)
        _elipse(ctx, 0, 50, 13 if expr == "sorprendido" else 18, 17)
        ctx.fill()
    elif expr == "preocupado":
        ctx.set_line_width(6)
        ctx.set_source_rgb(*TINTA)
        ctx.move_to(-26, 52)
        for i in range(1, 7):
            ctx.line_to(-26 + i * 52 / 6, 52 + (5 if i % 2 else -5))
        ctx.stroke()
    else:
        _linea(ctx, [(-20, 45), (0, 52), (20, 45)], 7, TINTA)

    # gota de sudor
    if expr in ("preocupado", "asustado"):
        ctx.set_source_rgba(0.6, 0.85, 1.0, 0.9)
        ctx.move_to(95, -70)
        ctx.curve_to(110, -45, 112, -30, 98, -28)
        ctx.curve_to(84, -30, 86, -45, 95, -70)
        ctx.fill()

    if delante:
        mano_i = brazo(-1, izq)
        mano_d = brazo(1, der)
        if brazos == "movil":
            movil(ctx, mano_d[0] - 5, mano_d[1] - 30, 0.9, brillo=1.0, angulo=-0.15)
    ctx.restore()


if __name__ == "__main__":
    # hoja de prueba con todas las expresiones y poses
    import sys
    W, H = 1800, 900
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_source_rgb(*NAVY)
    ctx.paint()
    casos = [("neutral", "abajo"), ("feliz", "saludo"), ("preocupado", "abajo"), ("aliviado", "movil"),
             ("sorprendido", "arriba"), ("asustado", "abrazo"), ("feliz", "señala"), ("neutral", "abrazo")]
    for i, (e, b) in enumerate(casos):
        lumi(ctx, 225 + (i % 4) * 450, 230 + (i // 4) * 440, 0.85, 0.5, expr=e, brazos=b,
             bombilla=1.0 if i == 6 else 0.0)
    surf.write_to_png(sys.argv[1])
