# Estado de la Superapp

Actualizado el 9 de diciembre de 2026, al terminar la pestaña Hoy (adelantada de F4).

Web en vivo: https://pauquevedo.github.io/superapp/ (F0 publicado el 9 de diciembre).

## Hecho: pestaña Hoy (rama `f4-hoy`)

| Bloque | Fuente | Nota |
|---|---|---|
| El tiempo | Bright Sky (datos abiertos del DWD), con avisos | **Berlín**, no Falkensee: la web es pública (decidido el 9 de diciembre) |
| Autobahn | Autobahn GmbH | A10, A100 y A111: avisos (traducidos al español) y cierres por obras. Es la foto de las 05:37; el enlace "Ver en directo" lleva a la web oficial |
| Cambio del euro | BCE | EUR/USD, EUR/GBP y EUR/CHF |
| Próximo festivo | Nager.Date | Brandemburgo |
| Alemania | tagesschau, DW, The Local | 5 titulares |
| Berlín y Brandemburgo | rbb24 y rbb24 Politik | 5 titulares |

Hoy es ahora la pestaña con la que abre la app. Código en `modules/hoy/` (un `build.py` y dos listas de fuentes). Cada bloque falla por su cuenta: si uno no responde, el resto sale y el punto se pone ámbar.

## Hecho: F1 (rama `f1-noticias`)

| Pestaña | Fuentes | Notas |
|---|---|---|
| Política | 10 (5 España, 5 Alemania) | Máximo 2 por fuente para que salgan los dos países |
| España | 7 portadas | Máximo 2 por fuente |
| Madrid | 7 secciones locales | Máximo 2 por fuente |
| Deporte | 10 (Real Madrid/LaLiga, tenis, MotoGP, esports) | AS fútbol solo entra con Real Madrid, LaLiga o Champions. BBC tenis descartada: colaba promos que no eran deporte |
| Juegos | 11 (español e inglés) | Ocio: lanzamientos, análisis, Switch 2, PS5, PC, Xbox |
| Gaming pro | 8 | Industria: móvil, UA, monetización, negocio |
| SDKs | 6 | Publican poco: mira hasta 30 días atrás |

Cada pestaña sale con su `data/<id>.json` ya generado, para que la web no quede vacía al aprobar el PR (lo comprueba un test). Desde ahí, el job diario las actualiza. 76 tests en verde y revisión en Chrome a 390, 884 y 1440 px de las 8 pestañas de noticias.

## Hecho: F0 (rama `f0-shell-adtech`)

| Pieza | Estado |
|---|---|
| Shell (`index.html`) | Barra con las 12 pestañas de `tabs.json` en el orden acordado. Estilo editorial: Newsreader para titulares y sans del sistema para el resto. Claro y oscuro. Revisado en 1440 px, Fold desplegado (884 px), móvil (390 px) y pantalla exterior del Fold (344 px) |
| AdTech, de punta a punta | 9 fuentes (`modules/adtech/sources.yaml`), ranking sin IA, 3 destacados + 7 titulares, estado de cada fuente. Si fallan todas, conserva los titulares anteriores |
| Finanzas | Enlace al radar (`cfo-app-html5`) con el aviso "En construcción" |
| Resto de pestañas | Aviso "Llega en F1/F3/F4". Calendario y Cerca de mí, marcadas como privadas |
| Job diario | `.github/workflows/superapp.yml`: tests, un job por pestaña, commit de `data/*.json` y publicación en Pages, cada día a las 04:37 UTC. Pages solo recibe los datos de pestañas públicas (`pipeline/site.py`) |
| Tests | 74 pruebas (pytest): feeds, ranking, pestaña completa, registro, runner, montaje de la web y controles de seguridad del HTML. Además, 23 comprobaciones en Chrome sin cabeza y una revisión QA independiente |

Cómo elige los destacados sin IA: peso de la fuente × antigüedad (cada 12 h vale la mitad) × palabras clave (CTV, móvil, SDK, DSP…) × cuántas fuentes cuentan la misma historia. Los 3 destacados salen de fuentes distintas y ninguna fuente ocupa más de 3 huecos. Los medios generalistas (Ad Age, Adweek, PPC Land, TV Technology) solo entran con titulares de adtech.

## Pendiente de Pau

1. Aprobar el PR de la pestaña Hoy (Merge pull request → Confirm merge). Al minuto o dos, la web se actualiza sola.
2. Repo público y Pages con Source = GitHub Actions: hecho el 9 de diciembre.

## Siguiente

| Fase | Qué | Nota |
|---|---|---|
| Mejoras AdTech | Más peso a Smadex, competidores (Moloco, AppLovin, Unity, Liftoff, Mintegral) y CTV | Pendiente de que Pau la use unos días |
| SDKs | Versiones publicadas de los SDKs de anuncios (releases de GitHub) | Por verificar desde Actions |
| F2 | Resumen diario de 3 líneas por pestaña con un modelo barato, etiquetado como IA | Antes: coste estimado y tu sí |
| F3 | Calendario (login de Google en el navegador, sin publicar nada) y Cerca de mí | Necesita crear un ID de cliente OAuth en Google Cloud |
| F4 | Pulido para el Fold (Hoy ya está hecha) | Incluye un service worker para abrir la app sin ninguna conexión y poder añadirla a la pantalla de inicio. Hoy, si los datos no cargan, enseña lo último guardado y lo avisa |

## Decisiones tomadas (8 y 9 de diciembre)

| Tema | Decisión |
|---|---|
| Idioma | Español |
| Alojamiento | GitHub Pages pública, con el repo público |
| Política | España y Alemania |
| Juegos / Gaming pro | Juegos = ocio; Gaming pro = industria |
| Deporte | Real Madrid y LaLiga, esports, tenis y MotoGP |
| Cerca de mí | Berlín y Potsdam, ocio y cultura |
| Calendario | Login de Google en el navegador; nada publicado |
| Estilo | Editorial (boceto aprobado el 9 de diciembre) |
| Tiempo en Hoy | Berlín (la web es pública) |
| Autobahn en Hoy | A10, A100 y A111 |

## Decisiones abiertas

1. **Cerca de mí**: con Berlín y Potsdam ya no revela dónde vives. ¿Sigue privada o pasa a pública? Si pasa a pública, puede ser una pestaña de noticias normal en F1.
2. **Índices de bolsa en Hoy** (DAX, IBEX, S&P 500): Stooq dejó de servirlos gratis (404 el 9 de diciembre). Opciones: una clave gratuita (Twelve Data o Alpha Vantage, en GitHub Secrets) o dejarlos solo en Finanzas.
3. **Resultados de LaLiga**: football-data.org pide una clave gratuita. Deporte ya tiene noticias; la tabla y los partidos esperan a esa clave.
4. **Finanzas**: cuando el radar publique su web, se añade `embed_url` en `tabs.json` y se verá dentro de la pestaña.
5. **Hora del job**: 04:37 UTC (05:37 en Berlín en invierno, 06:37 en verano). ¿Quieres una segunda pasada por la tarde?

## A tener en cuenta (de la revisión QA del 9 de diciembre)

- **Sin ninguna conexión** la app aún no abre: falta el service worker (F4). Si la página carga pero los datos no, enseña lo último guardado y lo avisa.
- **Mismo origen**: todas las webs de `pauquevedo.github.io` comparten origen, así que pueden leer lo que la app guarda en el navegador. Hoy solo guarda titulares públicos. En F3 el login de Google no debe guardar nada en `localStorage`, y si el radar se incrusta en Finanzas, el marco no le aísla de la app (son webs tuyas, pero conviene saberlo). Un dominio propio lo evitaría.
- **main protegida**: si algún día se protege `main` para aceptar solo PRs, el commit diario de datos fallará y habrá que dar permiso al bot.
- **"Run workflow" en otra rama** guarda los datos en esa rama y no publica la web.

## Cómo saber si todo va bien

- En GitHub → Actions → superapp, la ejecución diaria sale en verde.
- En la web, el punto junto a "Actualizado": verde si todo va bien; ámbar si alguna fuente falló o los datos tienen más de 30 horas; rojo si no hay datos.
