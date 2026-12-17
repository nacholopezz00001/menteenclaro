# Cómo dejar la cuenta publicando sola (gratis)

**Cómo funciona:** las imágenes y los textos se guardan en un repositorio de GitHub. Cada día a las 19:00 (hora de España), GitHub ejecuta `publicar.py` en sus servidores. Ese programa sube el siguiente carrusel a Instagram mediante la API oficial. Tu ordenador puede estar apagado.

Calendario: los posts 01-07 los has programado tú en Meta Business Suite. Los automáticos empiezan con el **08 el 25 de diciembre** (se cambia en `config.json` → `empezar_desde`).

> ⚠️ Los tokens son como contraseñas: **no me los pegues en el chat**. Pégalos tú directamente en GitHub (paso 4).

---

## 1. Cuenta de GitHub (2 min)
1. Entra en https://github.com/signup y crea una cuenta gratis.
2. Dime tu **nombre de usuario de GitHub**. Yo creo el repositorio `menteenclaro` y subo todo. En algún momento te saldrá una ventana para iniciar sesión en GitHub: acéptala.

## 2. App de Meta para usar la API (10 min)
1. Entra en https://developers.facebook.com con tu Facebook y pulsa **Empezar** para darte de alta como desarrollador.
2. **Mis apps → Crear app**.
   - Caso de uso: **"Administrar mensajes y contenido en Instagram"** (API de Instagram con inicio de sesión de Instagram).
   - Nombre: `Mente en Claro Publicador`. No hace falta tener empresa.
3. Dentro de la app: **Instagram → Configuración de la API con inicio de sesión de Instagram**.
4. En **"Generar tokens de acceso"**, pulsa **Añadir cuenta** e inicia sesión con `@menteenclaro`. Acepta los permisos (como mínimo, `instagram_business_basic` e `instagram_business_content_publish`).
5. Pulsa **Generar token** y **cópialo** (empieza por `IG...`). Dura 60 días, pero el sistema lo renueva solo cada día.

La app puede quedarse en modo desarrollo: para publicar en tu propia cuenta no hace falta que Meta la revise.

## 3. Token de GitHub para renovar el de Instagram (2 min)
1. En GitHub: foto de perfil → **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
2. Nombre: `renovar-token-ig`. Caducidad: la máxima que te deje.
3. **Repository access → Only select repositories →** `menteenclaro`.
4. **Permissions → Repository permissions → Secrets → Read and write**.
5. Genera el token y **cópialo**.

## 4. Pegar los dos tokens en el repositorio (1 min)
En el repositorio `menteenclaro`: **Settings → Secrets and variables → Actions → New repository secret**:

| Name | Secret |
|---|---|
| `IG_TOKEN` | el token de Instagram del paso 2 |
| `GH_PAT` | el token de GitHub del paso 3 |

## 5. Comprobarlo
Pestaña **Actions → Publicar en Instagram → Run workflow**. Antes del 25 de diciembre dirá "Todavía no toca" (es normal). Desde ese día publica uno diario. Si algo falla, el registro de esa ejecución dice qué ha pasado: pásamelo.

---

## Mantenimiento (lo hago yo)
- Cuando queden pocos posts, escribo otro lote en `posts_loteN.json`, ejecuto `python generar.py` y lo subo.
- `publicados.txt` lleva la cuenta de lo que ya ha salido. No hace falta tocarlo.
