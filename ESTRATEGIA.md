# Cuenta 1 · Instagram — "Mente en Claro"

## Decisión

| Punto | Elección | Por qué |
|---|---|---|
| Nicho | Psicología y comportamiento humano explicados fácil | Contenido que la gente **guarda y comparte** (lo que más empuja el algoritmo), inagotable, sin cara y 100 % automatizable |
| Idioma / mercado | Español (España + Latinoamérica) | +500 M de hablantes y menos competencia de calidad que en inglés |
| Nombre | **Mente en Claro** · usuario `@menteenclaro` | Corto, se entiende. Alternativas si está cogido: `@menteenclaro.es`, `@la.mente.en.claro`, `@psico.enclaro` |
| Formato | Carruseles (fase 1) → Reels a partir de los mismos carruseles (fase 2) | Los carruseles se hacen gratis con código; los reels se sacan de las mismas diapositivas |
| Cara | Ninguna (*faceless*) | Escalable y replicable para otras cuentas |
| Coste | 0 € | Python + Pillow + Meta Business Suite (todo gratis) |

## Estilo visual

- Fondo azul noche `#0F1B2D`, texto crema `#F4EDE1`, acento ámbar `#F2A541`.
- Títulos en Georgia negrita (serio, "de libro"), texto en Segoe UI.
- Formato 1080×1350 (vertical 4:5, el que más ocupa en el feed).
- Estructura fija de cada carrusel: **portada con gancho → 4-6 diapositivas de contenido → cierre con llamada a guardar/compartir/seguir**.

## Pilares de contenido (rotan cada día)

1. **Sesgos y trampas mentales** — cómo te engaña tu cerebro.
2. **Relaciones y comunicación** — por qué la gente actúa como actúa.
3. **Hábitos, estudio y productividad** — técnicas con respaldo científico.
4. **Emociones** — ansiedad, procrastinación, autoestima (sin dar consejo clínico).
5. **Experimentos famosos** — historias que enganchan.

Regla de oro: solo efectos con respaldo serio. Nada de mitos de psicología pop (ni "usamos el 10 % del cerebro" ni "cerebro izquierdo/derecho"). Esto da credibilidad y evita que nos denuncien el contenido.

## Bio

> 🧠 Psicología que explica tu día a día
> Sesgos · Hábitos · Relaciones
> 📌 Guarda lo que te sirva
> ⬇️ Guía gratis

(El enlace "Guía gratis" se activa en la fase 3.)

## Frecuencia

- 1 carrusel al día (hora: 19:00-21:00, hora de España).
- Fase 2: +1 reel al día.
- Historias: repostear el carrusel del día con una encuesta (2 minutos a mano, opcional).

## Automatización

| Paso | Cómo | Quién |
|---|---|---|
| Ideas + textos | Lotes de 7-30 posts en `posts.json` | Claude |
| Diapositivas | `generar.py` crea las imágenes y el texto del post | Automático |
| Publicación (fase 1) | Subir el lote a **Meta Business Suite → Planificador** (gratis). ~15 min/semana | Tú |
| Publicación (fase 2) | Script con la API oficial de Instagram (gratis) para que se publique solo | Claude lo monta cuando la cuenta esté creada |

Nada de bots de seguir, dar likes o mandar mensajes: eso es lo que hace que Instagram bloquee cuentas.

## Monetización (por fases)

1. **0 → 5.000 seguidores:** solo crecer. Publicar cada día sin falta.
2. **5.000+:** afiliados de Amazon (gratis) recomendando libros de psicología relacionados con cada post.
3. **10.000+:** guía o ebook propio en Gumroad (plan gratis, se queda comisión por venta) + colaboraciones pagadas.

## Lo único que tienes que hacer tú

1. Crear la cuenta de Instagram con el nombre de arriba (yo no puedo crear cuentas por ti).
2. Pasarla a **cuenta profesional → Creador** (Configuración → Tipo de cuenta).
3. Poner la foto de perfil (`salida/perfil.png`) y la bio.
4. Subir el lote de posts al planificador de Meta Business Suite.
