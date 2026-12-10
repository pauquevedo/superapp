# Estado de la Superapp

Actualizado el 10 de diciembre de 2026: capa de IA con Claude y Gemini contrastándose (rama `ia-contraste`).

## Hecho: Claude y Gemini se contrastan (rama `ia-contraste`)

Las claves `ANTHROPIC_API_KEY` y `GEMINI_API_KEY` ya estaban en GitHub → Settings → Secrets and variables → Actions. Ahora las usa un job nuevo, **IA (Claude y Gemini)**, que corre después de las pestañas y antes de guardar los datos. La página sigue sin llamar a ninguna IA.

| Función | Dónde | Cómo |
|---|---|---|
| Resumen verificado | Las 9 pestañas de noticias | Gemini escribe 3 líneas; Claude comprueba cada una contra los titulares: la deja, la corrige o la descarta |
| Lo clave, según dos IAs | AdTech, Gaming pro, SDKs | Cada modelo elige 3 titulares sin ver al otro; arriba los que eligen los dos |
| Claude vs Gemini | AdTech, los lunes | Misma pregunta a los dos, en dos columnas, y una línea de en qué coinciden y en qué difieren. Se queda toda la semana |
| Cómo lo cuenta cada país | Política ES y DE | Claude busca una noticia que salga en los dos países; los dos modelos describen el enfoque de cada prensa, sin opinar |

| Pieza | Detalle |
|---|---|
| Configuración | `ai.yaml`: modelos (`claude-haiku-5-5`, `gemini-3.5-flash-lite`), pestañas de cada función, la pregunta semanal y el freno de 45 llamadas por ejecución |
| Código | `pipeline/ai.py`. Solo manda titulares (título y medio). Toda respuesta se comprueba (ids reales, textos cortados) antes de guardarse |
| Si falla | Esa función se queda fuera ese día y la pestaña sale igual. Si un modelo no responde a nada (clave o modelo mal), el job sale en rojo como aviso, pero los datos se guardan |
| Coste | Unas 30 llamadas al día. Estimado: menos de 1 € al mes. El resumen de cada ejecución en GitHub → Actions muestra llamadas, tokens y coste |
| Pruebas | 24 tests nuevos con modelos simulados (sin red ni coste); capturas a 390 y 1440 px sin errores. 6 ejecuciones reales en el PR: la última, verde y sin avisos (28 llamadas, 0 fallidas) |
| Coste real | 0,015 $ por ejecución completa, con el "Claude vs Gemini" incluido: unos 0,45 $ al mes |

Ajustes tras las pruebas reales: Claude Haiku 5.5 no acepta `temperature`; los dos modelos razonan antes de contestar, así que se les deja margen de tokens; Gemini a veces devuelve el JSON dentro de una lista o con comillas sueltas, así que se lee igual y, si no, se reintenta una vez.

Pendiente de ver: "Cómo lo cuenta cada país" solo sale cuando una misma noticia aparece en Política ES y en Política DE. En las pruebas de hoy no había ninguna en común, así que esa tarjeta todavía no se ha visto con datos reales.


## Hecho: siempre en claro y modo noche opcional (rama `diseno-claro`)

En la tablet en modo oscuro, la app salía casi negra ("super oscuro, ¿no habíamos quedado en nórdico?"). Ahora:

| Qué | Cómo |
|---|---|
| Claro siempre | Ya no copia el modo oscuro del dispositivo. `color-scheme: only light` evita que el navegador la oscurezca por su cuenta |
| Modo noche opcional | Botón de la luna en la cabecera. Se recuerda en cada dispositivo. Paleta pizarra polar suave, no negra |
| Más bonito | El cielo de la tarjeta del tiempo se ve de verdad, y las tarjetas tienen un poco más de relieve |
| Para que la app instalada se actualice | El service worker sube a `superapp-v3` |

Pruebas: los tests del repo; capturas iguales con el dispositivo en claro y en oscuro; modo noche en Hoy, noticias, Radio y Calendario a 344, 390, 884 y 1440 px; el botón con teclado y lector de pantalla; la elección se mantiene al recargar.

## Hecho: diseño Calma Nórdica (rama `diseno-calma-nordica`, PR #8)

Publicado el 9 de diciembre por la noche: Pau pidió a Claude que fusionara el PR #8 porque estaba con la tablet, sin sesión en GitHub.

Rehecho el aspecto de toda la app con el brief "Calma Nórdica" (Things 3 × iA Writer × Apple Weather). Sistema completo en `docs/DISENO.md`.

| Pieza | Qué cambia |
|---|---|
| Base | Colores nuevos en claro y oscuro (alabastro, tarjetas blancas, filetes del 8 %). El color solo informa |
| Cabecera y navegación | Una línea; navegación fija y translúcida; pastillas ligeras que no "saltan" al activarse; subpestañas más bajas con el tinte de la sección; línea de estado discreta |
| Hoy | Rejilla bento de 12 columnas (2 en el Fold abierto, 1 en el móvil) |
| El tiempo | Iconos SVG propios (sol, intervalos, nubes, lluvia, nieve, tormenta, niebla, granizo, viento), tinte según el cielo, barra de temperaturas de hoy y mañana, lluvia/probabilidad/rachas y avisos del DWD en franja ámbar (roja si son graves) |
| Autobahn | Escudos azules, punto verde/ámbar/rojo y obras plegadas en un desplegable |
| Bolsa, Euro, Festivo, Noticias, Fuentes | En el mismo estilo (diseño de Claude: el brief llegó cortado). Fuentes, plegada salvo que falle alguna |
| Noticias y Radio | Mismas tarjetas; destacado principal como portada en escritorio; emisoras de igual alto; reproductor flotante translúcido |
| Sin tocar | Formato de los JSON, Finanzas (iframe y enlace), caché, modo sin conexión, radio (HLS, pantalla de bloqueo, reconexiones), CSP y DOM seguro |

Decisiones tomadas por el camino: el dato de viento se rotula "Rachas" porque es la racha máxima (`gust_max`), no el viento medio; en las tarjetas más estrechas "Probabilidad" se ve como "Prob."; la fila de "Mañana" va en dos líneas para que no se corte ninguna descripción.

Pruebas: los tests del repo en verde; capturas de Hoy, una pestaña de noticias, Radio, Finanzas y Calendario a 344, 390, 820, 884 y 1440 px, en claro y oscuro, sin desbordes ni errores; estados simulados (sol, nieve, tormenta, niebla, avisos, accidentes, fuentes caídas, sin datos); radio sonando con la barra completa y la mini-barra; teclado, foco visible, lector de pantalla y movimiento reducido.

Revisión QA independiente: sin bloqueos. Encontró 2 regresiones (en el móvil, la barra de secciones arrancaba desplazada y difuminaba "Hoy"; con errores largos, la lista de fuentes aplastaba los nombres) y 5 detalles (contraste de enlaces, etiquetas y subpestaña activa; fin de los avisos sin el día; festivo con `days: null`; cifras con la letra del sistema muy grande; textos de `DISENO.md`). Todo arreglado y vuelto a probar. Sin verificar: Safari y Samsung Internet (solo había Chrome), los dispositivos reales, emisoras reales y el modo sin ninguna conexión del service worker.

## Hecho: mejoras de Hoy y Radio (rama `mejoras-radio-hoy`)

- **Hoy → Bolsa**: DAX, IBEX 35, EURO STOXX 50 y S&P 500, con el cierre y el cambio respecto al día anterior. Fuente: Yahoo Finance (gratis, sin clave). Es una fuente no oficial: si un día falla, el panel dice "Sin datos de bolsa" y el resto de Hoy sigue igual.
- **Radio**: Europa FM (bloqueada fuera de España) sustituida por **Cadena Dial**. Suenan 28 de 28 desde GitHub.
- **Logos de RTVE** (RNE, Radio 3, Radio Clásica) nítidos: ahora salen de `modules/radio/logos/`, copiados de Wikimedia Commons (dominio público). En la lista de emisoras, `"logo"` puede ser una URL https o un archivo de esa carpeta.

## Hecho: diseño Modular e instalable (rama `layout-modular`; el aspecto lo sustituye Calma Nórdica)

- **6 secciones arriba** con color propio: Hoy, Radio, Finanzas, Noticias, Trabajo, Personal. Las pestañas de cada sección salen debajo (Noticias: Política ES, Política DE, Juegos, Deporte, Madrid, España; Trabajo: AdTech, Gaming pro, SDKs; Personal: Calendario, Cerca de mí). Cada sección recuerda la última pestaña abierta.
- **Hoy en paneles de color**: tiempo (azul), Autobahn (naranja), euro (oro), próximo festivo (verde).
- **Finanzas a pantalla completa**, sin cabecera propia.
- **Instalable** (PWA): en el Fold, Chrome → menú ⋮ → "Añadir a pantalla de inicio". Abre sin barra del navegador y, sin conexión, enseña lo último que leyó. Icono nuevo con los 6 colores.
- Brief del diseño: `docs/DISENO.md`. Las secciones se definen en `tabs.json` (`groups` y el campo `group` de cada pestaña).


## Hecho: Política en dos pestañas y Finanzas (rama `politica-es-de`)

- **Política ES** (El País, El Mundo, ABC, elDiario.es, El Confidencial) y **Política DE** (tagesschau, Spiegel, FAZ, Zeit, DW): 10 titulares cada una, como máximo 3 por medio.
- **Finanzas**: el radar ya está publicado (https://pauquevedo.github.io/cfo-app-html5/) y se ve dentro de la pestaña, con un enlace para abrirlo aparte. El repo del radar no se ha tocado.

Web en vivo: https://pauquevedo.github.io/superapp/ (F0 publicado el 9 de diciembre).

## Hecho: pestaña Radio (rama `feature/radio`)

Pestaña 📻 Radio justo después de Hoy, pública. Cómo se usa y cómo se cambia la lista: `docs/RADIO.md`.

| Pieza | Estado |
|---|---|
| Lista | `modules/radio/stations.config.json`: 28 emisoras (14 de España y 14 de Alemania), una por línea, todas con su URL oficial https y 11 con su web oficial para el logo |
| Job | `modules/radio/build.py`: busca en Radio Browser (de1, nl1 y at1), usa la URL fija, comprueba que cada stream suena por https (hasta 3 intentos) y escribe `data/radio.json` con los logos dentro (WebP de 128 px; nunca SVG). Las caídas se marcan con su motivo (país, sin https, caída) y nunca se borran; un fallo en una emisora no para las demás. Corre los lunes, con "Run workflow" y si la última comprobación tiene más de 6 días (`"refresh": "weekly"` en `tabs.json`) |
| Reproductor | Rejilla con logo, nombre y ciudad; barra abajo con anterior, play/pausa, siguiente y volumen; mini-barra en las demás pestañas (el audio sigue sonando); controles en la pantalla de bloqueo (Media Session); recuerda la última emisora y el volumen y nunca arranca sola. Si se corta, reconecta solo hasta 3 veces |
| HLS | hls.js 1.7.5 (versión light, Apache 2.0) en `assets/vendor/`, solo se carga si el navegador no reproduce HLS por sí mismo |
| Seguridad | La página solo pide a otras webs el audio y, con hls.js, sus listas HLS, siempre por https. Código, datos y logos salen de la propia web |
| Pruebas | 154 tests en verde. En Chrome, 33 comprobaciones con audio real (suena, sigue al cambiar de pestaña, mini-barra, pausa, siguiente, parar, HLS con y sin hls.js, recuerda emisora y volumen) y 13 más de la revisión (pausa mientras carga, reconexión tras un corte simulado, lista vacía, sin peticiones externas); capturas a 344, 390, 884 y 1440 px, en claro y oscuro |
| Revisión QA independiente | 14 observaciones, todas atendidas. La importante: las pruebas exigían 28 emisoras, así que añadir una habría parado todas las pestañas; ahora un error en la lista solo afecta a la Radio. La única que queda abierta es la decisión 8 |

Comprobación del 9 de diciembre desde GitHub (donde corre el job semanal): suenan 27 de 28 (España 13 de 14, Alemania 14 de 14). Europa FM solo emite para España (HTTP 451). Desde la sesión de Claude, además, Kiss FM cortaba la conexión; desde GitHub suena.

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

1. Mirar la app en el iPad (Safari: no se pudo probar en la sesión), en el Fold plegado y abierto y en el Mac. Debe verse clara aunque el dispositivo esté en oscuro; la luna activa el modo noche.
2. Aprobar el PR de la Radio (Merge pull request → Confirm merge). Al minuto o dos, la web se actualiza sola.
3. La primera vez, lanzar el job a mano: Actions → superapp → Run workflow (pasos en `docs/RADIO.md`).
4. Probar en el Fold: que suena, que sigue al cambiar de pestaña y que salen los controles en la pantalla de bloqueo.

## Siguiente

| Fase | Qué | Nota |
|---|---|---|
| Radio, fase 2 | Podcasts: los 5 últimos episodios de cada programa de `modules/radio/podcasts.config.json`, por RSS, con el mismo reproductor | Sin construir. Solo anotado |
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
| Estilo | Calma Nórdica, siempre en claro con modo noche opcional (10 de diciembre). Antes: Editorial y luego Modular |
| Tiempo en Hoy | Berlín (la web es pública) |
| Autobahn en Hoy | A10, A100 y A111 |
| Radio | Boceto aprobado el 9 de diciembre. URLs oficiales antes que copias. hls.js alojado en el repo, no en un CDN |

## Decisiones abiertas

1. **Cerca de mí**: con Berlín y Potsdam ya no revela dónde vives. ¿Sigue privada o pasa a pública? Si pasa a pública, puede ser una pestaña de noticias normal en F1.
2. **Índices de bolsa en Hoy** (DAX, IBEX, S&P 500): Stooq dejó de servirlos gratis (404 el 9 de diciembre). Opciones: una clave gratuita (Twelve Data o Alpha Vantage, en GitHub Secrets) o dejarlos solo en Finanzas.
3. **Resultados de LaLiga**: football-data.org pide una clave gratuita. Deporte ya tiene noticias; la tabla y los partidos esperan a esa clave.
5. **Hora del job**: 04:37 UTC (05:37 en Berlín en invierno, 06:37 en verano). ¿Quieres una segunda pasada por la tarde?
6. ~~**Europa FM**~~ (resuelto: cambiada por Cadena Dial): su stream oficial está bloqueado fuera de España. Hay copias no oficiales en Radio Browser; no se usan. ¿La cambiamos por otra emisora (por ejemplo Cadena Dial o Melodía FM) o se queda por si suena desde Alemania?
7. **Logos de RTVE**: RNE, Radio 3 y Radio Clásica usan el favicon de rtve.es, que se ve algo borroso. RTVE no publica un icono mejor; se podría poner uno a mano con `logo`.
8. **Seguridad antes del Calendario (F3)**: para hls.js la página puede pedir datos a cualquier web https (`connect-src https:`). Hoy no guarda nada privado, así que es aceptable; antes de meter el login de Google conviene cerrarlo (por ejemplo, quitar hls.js si solo hace falta en Firefox).
9. **Gris terciario** (`--ink-3`, `#9A9AA3`, el del brief): sobre blanco da un contraste de 2,8:1, por debajo de lo recomendado para letra pequeña. Solo se usa en horas, fuentes de los titulares y pies de tarjeta (datos y enlaces van en `--ink-2`), y la línea de estado se oscurece si hay un aviso. Si en el Fold cuesta leerlo, se puede oscurecer un punto.

## A tener en cuenta (de la revisión QA del 9 de diciembre)

- **Sin ninguna conexión** la app aún no abre: falta el service worker (F4). Si la página carga pero los datos no, enseña lo último guardado y lo avisa.
- **Mismo origen**: todas las webs de `pauquevedo.github.io` comparten origen, así que pueden leer lo que la app guarda en el navegador. Hoy solo guarda titulares públicos. En F3 el login de Google no debe guardar nada en `localStorage`, y si el radar se incrusta en Finanzas, el marco no le aísla de la app (son webs tuyas, pero conviene saberlo). Un dominio propio lo evitaría.
- **main protegida**: si algún día se protege `main` para aceptar solo PRs, el commit diario de datos fallará y habrá que dar permiso al bot.
- **"Run workflow" en otra rama** guarda los datos en esa rama y no publica la web.
- **Radio y COPE**: los servidores mp3 de COPE, Cadena 100 y Rock FM rechazan a veces la conexión segura; por eso se usan sus streams HLS oficiales, que respondieron siempre. Si un lunes alguna sale caída, el job vuelve a probar el lunes siguiente.

## Cómo saber si todo va bien

- En GitHub → Actions → superapp, la ejecución diaria sale en verde.
- En la web, el punto junto a "Actualizado": verde si todo va bien; ámbar si alguna fuente falló o los datos tienen más de 30 horas; rojo si no hay datos.
