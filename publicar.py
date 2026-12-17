"""Publica en Instagram el siguiente carrusel pendiente (uno por ejecución).

Usa la API oficial de Instagram (inicio de sesión con Instagram). Gratis.
Pensado para ejecutarse cada día desde GitHub Actions (.github/workflows/publicar.yml).

Variables de entorno:
  IG_TOKEN           token de acceso de larga duración de Instagram
  GITHUB_REPOSITORY  usuario/repositorio (lo pone GitHub Actions solo)

Uso:
  python publicar.py             publica el siguiente post pendiente
  python publicar.py --simular   enseña lo que haría, sin llamar a Instagram
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = Path(__file__).parent
CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8-sig"))
# Token de "inicio de sesión con Instagram" (empieza por IG) -> graph.instagram.com
# Token de usuario del sistema de Meta (empieza por EAA, no caduca) -> graph.facebook.com
TOKEN_IG = os.environ.get("IG_TOKEN", "").startswith("IG")
API = f"https://graph.{'instagram' if TOKEN_IG else 'facebook'}.com/{CFG['version_api']}"
REGISTRO = BASE / "publicados.txt"


def llamar(metodo, ruta, **params):
    params["access_token"] = os.environ["IG_TOKEN"]
    datos = urllib.parse.urlencode(params).encode()
    url = f"{API}/{ruta}" if not ruta.startswith("http") else ruta
    if metodo == "GET":
        req = urllib.request.Request(f"{url}?{datos.decode()}")
    else:
        req = urllib.request.Request(url, data=datos, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        error = e.read().decode(errors="replace").replace(os.environ["IG_TOKEN"], "***")
        sys.exit(f"Error de Instagram ({e.code}) en {ruta}: {error}")


def esperar_listo(contenedor, intentos=30):
    for _ in range(intentos):
        estado = llamar("GET", contenedor, fields="status_code").get("status_code")
        if estado == "FINISHED":
            return
        if estado in ("ERROR", "EXPIRED"):
            sys.exit(f"Instagram rechazó el contenedor {contenedor}: {estado}")
        time.sleep(5)
    sys.exit(f"El contenedor {contenedor} no estuvo listo a tiempo")


def buscar_cuenta():
    """Devuelve el id de la cuenta de Instagram a la que se publica."""
    if os.environ.get("IG_USER_ID"):
        cuenta = os.environ["IG_USER_ID"].strip()
    elif TOKEN_IG:
        cuenta = llamar("GET", "me", fields="user_id")["user_id"]
    else:
        paginas = llamar("GET", "me/accounts", fields="instagram_business_account").get("data", [])
        ids = [p["instagram_business_account"]["id"] for p in paginas if "instagram_business_account" in p]
        if not ids:
            sys.exit("No encuentro la cuenta de Instagram: guarda su id en el secret IG_USER_ID.")
        cuenta = ids[0]
    nombre = llamar("GET", cuenta, fields="username").get("username")
    print(f"Cuenta: @{nombre} ({cuenta})")
    return cuenta


def siguiente_post():
    hechos = set(REGISTRO.read_text(encoding="utf-8").split()) if REGISTRO.exists() else set()
    for carpeta in sorted(p for p in (BASE / "salida").iterdir() if p.is_dir()):
        if carpeta.name >= CFG["primer_id_automatico"] and carpeta.name not in hechos:
            return carpeta
    return None


def publicar_reel(simular):
    registro = BASE / "publicados_reels.txt"
    hechos = set(registro.read_text(encoding="utf-8").split()) if registro.exists() else set()
    pendientes = [v for v in sorted((BASE / "reels").glob("*.mp4"))
                  if v.stem >= CFG["reels_primer_id"] and v.stem not in hechos]
    if not pendientes:
        print("No quedan reels pendientes. Toca generar un lote nuevo.")
        return
    video = pendientes[0]
    repo = os.environ.get("GITHUB_REPOSITORY", "USUARIO/REPOSITORIO")
    url = f"https://raw.githubusercontent.com/{repo}/{CFG['rama']}/reels/{video.name}"
    texto = video.with_suffix(".txt").read_text(encoding="utf-8")
    print(f"Reel {video.stem}: {url}")
    if simular:
        print("Texto:\n" + texto)
        return
    cuenta = buscar_cuenta()
    cont = llamar("POST", f"{cuenta}/media", media_type="REELS", video_url=url,
                  caption=texto, share_to_feed="true")["id"]
    esperar_listo(cont, intentos=72)  # los vídeos tardan más en procesarse
    pub = llamar("POST", f"{cuenta}/media_publish", creation_id=cont)
    print(f"Reel publicado. Id: {pub['id']}")
    with registro.open("a", encoding="utf-8") as f:
        f.write(video.stem + "\n")


def main():
    simular = "--simular" in sys.argv
    reel = "--reel" in sys.argv
    inicio = CFG["reels_empezar_desde"] if reel else CFG["empezar_desde"]
    if dt.date.today() < dt.date.fromisoformat(inicio) and not simular:
        print(f"Todavía no toca: se empieza el {inicio}.")
        return
    if reel:
        return publicar_reel(simular)
    carpeta = siguiente_post()
    if carpeta is None:
        print("No quedan posts pendientes. Toca generar un lote nuevo.")
        return

    repo = os.environ.get("GITHUB_REPOSITORY", "USUARIO/REPOSITORIO")
    raiz = f"https://raw.githubusercontent.com/{repo}/{CFG['rama']}/salida/{carpeta.name}"
    imagenes = sorted(carpeta.glob("*.jpg"))[:10]  # Instagram admite hasta 10 por carrusel
    texto = (carpeta / "texto.txt").read_text(encoding="utf-8")
    print(f"Post {carpeta.name}: {len(imagenes)} imágenes")

    if simular:
        for im in imagenes:
            print("  ", f"{raiz}/{im.name}")
        print("Texto:\n" + texto)
        return

    cuenta = buscar_cuenta()

    hijos = []
    for im in imagenes:
        r = llamar("POST", f"{cuenta}/media", image_url=f"{raiz}/{im.name}", is_carousel_item="true")
        hijos.append(r["id"])
    for h in hijos:
        esperar_listo(h)

    carrusel = llamar("POST", f"{cuenta}/media", media_type="CAROUSEL",
                      children=",".join(hijos), caption=texto)["id"]
    esperar_listo(carrusel)
    pub = llamar("POST", f"{cuenta}/media_publish", creation_id=carrusel)
    print(f"Publicado. Id: {pub['id']}")

    with REGISTRO.open("a", encoding="utf-8") as f:
        f.write(carpeta.name + "\n")

    # Renovar el token de Instagram (dura 60 días). El de usuario del sistema no caduca.
    if not TOKEN_IG:
        return
    try:
        nuevo = llamar("GET", "https://graph.instagram.com/refresh_access_token",
                       grant_type="ig_refresh_token").get("access_token")
    except SystemExit as e:  # que un fallo al renovar no haga repetir el post mañana
        print(f"Aviso: no se pudo renovar el token. {e}")
        nuevo = None
    if nuevo:
        print(f"::add-mask::{nuevo}")
        (BASE / ".token_nuevo").write_text(nuevo, encoding="utf-8")


if __name__ == "__main__":
    main()
