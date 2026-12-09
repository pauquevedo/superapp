# Superapp

App personal de Pau: un único `index.html` con pestañas, que se abre cada día en el PC, el Mac y el Galaxy Z Fold.

**Web:** https://pauquevedo.github.io/superapp/ (cuando GitHub Pages esté activado, ver `docs/ESTADO.md`).

## Cómo funciona

```
GitHub Actions, cada día a las 04:37 UTC (o con "Run workflow")
  tests
  → un job por pestaña: modules/<pestaña>/sources.yaml → pipeline/ → data/<pestaña>.json
  → commit de data/*.json
  → publicar en GitHub Pages

En el navegador: index.html lee tabs.json y data/<pestaña>.json. Nunca llama a una IA.
```

- **Actualizar** solo vuelve a leer los JSON ya publicados. No gasta nada.
- Cada titular lleva titular, fuente, hora y enlace. Nunca el texto del artículo. Máximo 10 por pestaña, 3 destacados arriba.
- Si una fuente falla, la pestaña sale con las demás y lo avisa. Si fallan todas, se quedan los titulares anteriores marcados como antiguos.
- La app guarda en el dispositivo lo último que leyó: lo enseña al instante mientras carga lo nuevo, y si los datos no se pueden leer (red mala, GitHub caído) se queda con eso y lo avisa. Abrir la app sin ninguna conexión necesitará un service worker (previsto en F4).

## Qué hay en el repo

| Ruta | Qué es |
|---|---|
| `index.html` | La app entera: HTML, CSS y JS en un solo archivo |
| `tabs.json` | Registro de pestañas: orden, icono, nombre, pública o privada, tipo y sección (`groups` define las 6 secciones y su color) |
| `manifest.webmanifest`, `sw.js`, `assets/icons/` | Lo que hace la app instalable y que abra sin conexión |
| `docs/DISENO.md` | El sistema de diseño Calma Nórdica: colores, letra, rejilla y componentes |
| `modules/<pestaña>/sources.yaml` | Fuentes y reglas de una pestaña de noticias |
| `modules/<pestaña>/build.py` | Script propio de una pestaña con datos especiales (Hoy, Radio, resultados de Deporte…) |
| `modules/radio/stations.config.json` | Las emisoras de la Radio, una por línea (cómo cambiarlas: `docs/RADIO.md`) |
| `assets/vendor/` | hls.js (licencia Apache 2.0), para las emisoras HLS en navegadores que no las reproducen solos |
| `data/<pestaña>.json` | Datos publicados; los escribe el job diario |
| `pipeline/` | Scripts comunes en Python: descarga de feeds, ranking, registro, runner |
| `tests/` | Pruebas (pytest) |
| `assets/fonts/` | Newsreader (licencia OFL), alojada aquí para no depender de Google Fonts |
| `.github/workflows/superapp.yml` | El job diario y la publicación |
| `docs/ESTADO.md` | Hecho, pendiente y decisiones abiertas |
| `docs/FUENTES.md` | Fuentes verificadas para cada pestaña |
| `docs/RADIO.md` | Cómo funciona la Radio y cómo añadir o quitar emisoras |

## Tipos de pestaña (`kind` en `tabs.json`)

| kind | Qué hace |
|---|---|
| `news` | Titulares de RSS con el script común. Necesita `modules/<id>/sources.yaml` |
| `data` | Datos con un script propio. Necesita `modules/<id>/build.py` con `build(tab, now, root)` |
| `external` | Enlace a otra app (o, con `embed_url`, la app dentro de la pestaña). Es Finanzas |
| `soon` | Aviso de "llega en Fx" mientras la pestaña no existe |

Una pestaña con `"refresh": "weekly"` (la Radio) solo se regenera los lunes y con "Run workflow"; el resto, cada día.

Regla que comprueban los tests: una pestaña `private` nunca puede ser `news` ni `data`, porque sus datos acabarían publicados.

## Añadir una pestaña de noticias

1. Crea `modules/<id>/sources.yaml` copiando el de AdTech y cambiando las fuentes.
2. En `tabs.json`, cambia el `kind` de esa pestaña de `soon` a `news` (o añade una línea nueva con su `group`: la sección donde sale).
3. Genera sus primeros datos con `python -m pipeline.run --tab <id> --out data` y súbelos con el resto: al aprobar el PR la web se publica sin pasar por las fuentes, y un test avisa si falta el archivo.
4. Ejecuta `python -m pipeline.registry check` y `pytest`.

No hace falta tocar el workflow ni el `index.html`: el job lee la lista de pestañas de `tabs.json`.

## Probar en local

```bash
pip install -r requirements.txt
pytest
python -m pipeline.run --tab adtech   # regenera data/adtech.json con datos reales
python -m http.server 8000            # y abre http://localhost:8000
```

## Reglas del proyecto

- `pauquevedo/cfo-app-html5` (el radar de Finanzas) es de solo lectura: nunca commits, ramas ni PRs allí.
- Ninguna clave ni dato personal en el HTML ni en los JSON publicados. Las claves van en GitHub → Settings → Secrets and variables → Actions.
- Cada fase va en su rama y su PR; Pau aprueba el merge.
- Al cerrar una sesión larga se actualiza `docs/ESTADO.md`.
