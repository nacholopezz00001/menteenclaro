"""Renderiza fondos 3D en bucle para los reels, con Blender (gratis).

Uso:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b --factory-startup --python escenas3d.py -- cerebro
  (escenas: cerebro, red, tunel, galaxia; sin nombre = todas)
Salida: fondos3d/<escena>/0001.png ... (luego fondos.py los une en vídeo con brillo)
"""
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

BASE = Path(__file__).parent
FRAMES = 240          # 8 s a 30 fps, en bucle perfecto
RES = (720, 1280)
AZUL = (0.0015, 0.003, 0.010)
AMBAR = (1.0, 0.55, 0.12)
CREMA = (1.0, 0.92, 0.8)
CIAN = (0.25, 0.6, 1.0)


def limpiar():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = RES
    sc.render.fps = 30
    sc.frame_start, sc.frame_end = 1, FRAMES
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "Standard"   # colores saturados (el brillo se añade después)
    try:
        sc.eevee.taa_render_samples = 8
    except AttributeError:
        pass
    mundo = bpy.data.worlds.new("mundo")
    sc.world = mundo
    mundo.use_nodes = True
    mundo.node_tree.nodes["Background"].inputs[0].default_value = (*AZUL, 1)
    return sc


def emisivo(nombre, color, fuerza):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    n = m.node_tree.nodes
    n.clear()
    em = n.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = fuerza
    out = n.new("ShaderNodeOutputMaterial")
    m.node_tree.links.new(em.outputs[0], out.inputs[0])
    return m


def camara(sc, pos, mira=(0, 0, 0), lente=35):
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.data.lens = lente
    cam.location = pos
    objetivo = bpy.data.objects.new("objetivo", None)
    sc.collection.objects.link(objetivo)
    objetivo.location = mira
    c = cam.constraints.new("TRACK_TO")
    c.target = objetivo
    c.track_axis, c.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
    sc.camera = cam
    return cam, objetivo


def lineal(obj, ruta="rotation_euler", indice=2):
    for fc in obj.animation_data.action.fcurves if obj.animation_data and hasattr(obj.animation_data.action, "fcurves") else []:
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"


def girar(obj, eje=2, vueltas=1.0):
    obj.rotation_euler[eje] = 0
    obj.keyframe_insert("rotation_euler", index=eje, frame=1)
    obj.rotation_euler[eje] = 2 * math.pi * vueltas
    obj.keyframe_insert("rotation_euler", index=eje, frame=FRAMES + 1)
    hacer_lineal(obj)


def hacer_lineal(obj):
    """Interpolación lineal para que el bucle no frene (compatible con acciones por capas)."""
    act = obj.animation_data.action
    curvas = []
    if hasattr(act, "fcurves"):
        curvas = list(act.fcurves)
    if not curvas and hasattr(act, "layers"):
        for capa in act.layers:
            for tira in capa.strips:
                for bolsa in tira.channelbags:
                    curvas += list(bolsa.fcurves)
    for fc in curvas:
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"


def esfera(sc, pos, radio, mat, sub=1):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=radio, location=pos)
    o = bpy.context.active_object
    o.data.materials.append(mat)
    return o


# ---------- Escenas ----------
def cerebro():
    sc = limpiar()
    raiz = bpy.data.objects.new("cerebro", None)
    sc.collection.objects.link(raiz)
    malla = emisivo("malla", AMBAR, 1.6)
    nucleo = emisivo("nucleo", CIAN, 0.18)
    puntos = emisivo("puntos", CREMA, 2.5)
    for lado in (-1, 1):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1, location=(lado * 0.55, 0, 0))
        h = bpy.context.active_object
        h.scale = (0.62, 1.05, 0.8)
        tex = bpy.data.textures.new(f"pliegues{lado}", "VORONOI")
        tex.noise_scale = 0.25
        d = h.modifiers.new("pliegues", "DISPLACE")
        d.texture, d.strength = tex, 0.12
        w = h.modifiers.new("red", "WIREFRAME")
        w.thickness = 0.012
        h.data.materials.append(malla)
        h.parent = raiz
        # núcleo tenue dentro de cada hemisferio
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.85, location=(lado * 0.55, 0, 0))
        n = bpy.context.active_object
        n.scale = (0.58, 1.0, 0.75)
        n.data.materials.append(nucleo)
        n.parent = raiz
    random.seed(1)
    for _ in range(70):  # sinapsis brillantes
        v = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
        lado = 1 if v.x > 0 else -1
        p = Vector((lado * 0.55 + v.x * 0.62, v.y * 1.05, v.z * 0.8))
        s = esfera(sc, p, random.uniform(0.012, 0.03), puntos)
        s.parent = raiz
    girar(raiz, 2, 1)
    camara(sc, (0, -6.8, 1.6), lente=55)
    return sc


def red():
    sc = limpiar()
    random.seed(7)
    nodos = [Vector((random.gauss(0, 1.6), random.gauss(0, 1.6), random.gauss(0, 2.2))) for _ in range(140)]
    luz = emisivo("nodo", CREMA, 1.8)
    luz2 = emisivo("nodo2", AMBAR, 2.5)
    raiz = bpy.data.objects.new("red", None)
    sc.collection.objects.link(raiz)
    for i, p in enumerate(nodos):
        esfera(sc, p, random.uniform(0.03, 0.08), luz2 if i % 5 == 0 else luz).parent = raiz
    # conexiones: cada nodo con sus 2 vecinos más cercanos
    curva = bpy.data.curves.new("conexiones", "CURVE")
    curva.dimensions = "3D"
    curva.bevel_depth = 0.006
    for i, p in enumerate(nodos):
        vecinos = sorted(range(len(nodos)), key=lambda j: (nodos[j] - p).length)[1:3]
        for j in vecinos:
            sp = curva.splines.new("POLY")
            sp.points.add(1)
            sp.points[0].co = (*p, 1)
            sp.points[1].co = (*nodos[j], 1)
    ob = bpy.data.objects.new("conexiones", curva)
    ob.data.materials.append(emisivo("lineas", AMBAR, 0.9))
    sc.collection.objects.link(ob)
    ob.parent = raiz
    girar(raiz, 2, 0.5)
    camara(sc, (0, -6.5, 0.8), lente=28)
    return sc


def tunel():
    sc = limpiar()
    sep, n = 1.0, 40
    aro = emisivo("aro", AMBAR, 1.8)
    aro2 = emisivo("aro2", CIAN, 1.6)
    for i in range(n):
        bpy.ops.mesh.primitive_torus_add(major_segments=6, minor_segments=4, major_radius=1.6,
                                         minor_radius=0.025, location=(0, i * sep, 0),
                                         rotation=(math.pi / 2, (i % 3) * 0.12, 0))
        o = bpy.context.active_object
        o.data.materials.append(aro if i % 3 else aro2)
    cam, obj = camara(sc, (0, 0, 0), mira=(0, 10, 0), lente=22)
    # la cámara avanza exactamente 3 aros: el bucle encaja sin saltos
    for c, inicio in ((cam, 0), (obj, 10)):
        c.location.y = inicio
        c.keyframe_insert("location", index=1, frame=1)
        c.location.y = inicio + 3 * sep
        c.keyframe_insert("location", index=1, frame=FRAMES + 1)
        hacer_lineal(c)
    return sc


def galaxia():
    sc = limpiar()
    random.seed(3)
    raiz = bpy.data.objects.new("galaxia", None)
    sc.collection.objects.link(raiz)
    mats = [emisivo("g1", CREMA, 1.8), emisivo("g2", AMBAR, 2.2), emisivo("g3", CIAN, 1.8)]
    for i in range(500):
        brazo = i % 3
        r = random.uniform(0.2, 3.2)
        ang = r * 1.6 + brazo * 2 * math.pi / 3 + random.gauss(0, 0.25)
        p = (r * math.cos(ang), r * math.sin(ang), random.gauss(0, 0.12))
        esfera(sc, p, random.uniform(0.008, 0.03), mats[i % 3], sub=1).parent = raiz
    esfera(sc, (0, 0, 0), 0.08, emisivo("centro", AMBAR, 3), sub=3).parent = raiz
    girar(raiz, 2, 0.25)
    camara(sc, (0, -5.2, 3.6), lente=30)
    return sc


ESCENAS = {"cerebro": cerebro, "red": red, "tunel": tunel, "galaxia": galaxia}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    solo_un_frame = "--prueba" in args
    nombres = [a for a in args if a in ESCENAS] or list(ESCENAS)
    for nombre in nombres:
        sc = ESCENAS[nombre]()
        carpeta = BASE / "fondos3d" / nombre
        carpeta.mkdir(parents=True, exist_ok=True)
        if solo_un_frame:
            sc.frame_set(60)
            sc.render.filepath = str(carpeta / "prueba.png")
            bpy.ops.render.render(write_still=True)
        else:
            sc.render.filepath = str(carpeta) + "/"
            sc.render.use_overwrite = False      # si se corta, al relanzar sigue donde iba
            bpy.ops.render.render(animation=True)
        print("ESCENA OK", nombre)
