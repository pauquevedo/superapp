# Estado de la Superapp

Actualizado el 12 de diciembre de 2026: foto del día, personas del día y significados (rama `hoy-foto-personas-significados`).

## Hecho: portada de Hoy con foto, personas y significados

| Pieza | Qué |
|---|---|
| Foto | Arriba del todo: imagen del día de Wikipedia (es), con pie, autor y licencia. Si el pie delata un retrato de persona, no se muestra |
| Personas | «Nace» y «Muere» hoy (Wikipedia es): el más conocido de cada lista por visitas de 30 días, ponderado a favor de nombres de toda la vida. Sin fotos de personas |
| Palabras | Castellano: definiciones de la RAE al pulsar «Ver significado». Alemán: significado de Duden en alemán y traducción automática al castellano (MyMemory, gratis, sin IA) |
| Orden | Foto · Hoy es / Tal día como hoy · Personas, palabra ES, palabra DE (3 en fila en escritorio) · Tiempo… |
| Service worker | `superapp-v15` |

El despliegue del PR #32 falló en GitHub Pages (artefacto no encontrado, error transitorio de Actions) y se volvió a publicar con este cambio.

Decisión abierta: la traducción del alemán es automática y gratuita; si no te convence, se puede cambiar por un resumen de IA barato (pide confirmación de coste antes).

Actualizado el 11 de diciembre de 2026 a las 23:50: portada reordenada y palabra del día (rama `hoy-orden-palabras`).

## Hecho: portada de Hoy y palabra del día (rama `hoy-orden-palabras`)

| Pieza | Qué |
|---|---|
| Orden | Hoy es (arriba) · Palabra del día castellano y alemán · Tiempo \| Próximo festivo · Bolsa · Autobahn \| Euro · Noticias |
| Palabra del día | Castellano: RAE (`dle.rae.es`). Alemán: Duden, «Wort des Tages» (`duden.de/wort-des-tages`). Solo la palabra y, en alemán, su clase. Si una fuente falla, su tarjeta dice «Sin palabra» y el resto sigue |
| Service worker | `superapp-v14` |

Pruebas: `pytest` en verde (analizadores de RAE y Duden, fallo de una sola fuente); captura de la portada a 1440 px sin errores.

Actualizado el 11 de diciembre de 2026 a las 21:00: el tiempo de Hoy pasa a ser de 8 días y hora a hora (rama `hoy-tiempo-semana`).

## Hecho: el tiempo, hoy hora a hora y los 7 días siguientes (rama `hoy-tiempo-semana`)

| Pieza | Qué |
|---|---|
| Hora a hora | Las 24 horas de hoy en una franja que se desliza; la hora actual está marcada y la franja se sitúa en ella. Cada hora: temperatura, cielo, probabilidad de lluvia |
| 7 días siguientes | Lista con día de la semana, cielo, probabilidad de lluvia y mínima/máxima en una escala común a toda la semana |
| Fuente | Bright Sky (DWD), `last_date` pasa de hoy+2 a hoy+7 |
| Service worker | `superapp-v13` |

Pruebas: `pytest` en verde (tests de días por nombre de semana, horas en orden y del día sin horas); capturas de la tarjeta a 1440 px y 412 px sin errores.

Actualizado el 11 de diciembre de 2026 a las 01:40: Juegos móviles como séptima subpestaña de Juegos (rama `juegos-moviles`).

## Hecho: Juegos móviles (rama `juegos-moviles`)

| Pieza | Qué |
|---|---|
| Subpestaña | **Móviles** dentro de Juegos: Pocket Gamer, Pocket Gamer Biz, Mobile Gamer, Gaming on Phone; de Hobby Consolas, Vandal y 3DJuegos solo lo que hable de móvil |
| Service worker | `superapp-v12` |

## Hecho: Juegos con subpestañas (rama `juegos-subpestanas`)

| Pieza | Qué |
|---|---|
| Sección | **Juegos** sale de Noticias y es una sección propia en la fila de arriba (morado), detrás de Noticias |
| Subpestañas | Xataka · IGN · Nintendo · PC · PlayStation · Xbox; cada una con 10 titulares, 3 destacados y foto |
| Fuentes | 17 feeds (detalle en `docs/FUENTES.md`). En las de plataforma, Vandal, 3DJuegos y Eurogamer.es entran filtradas |
| Quitado | La pestaña Juegos antigua (`modules/juegos`, `data/juegos.json`) |
| Service worker | `superapp-v11` |

Abierto: Xataka va entera (también tecnología que no es de juegos). Si Pau la quiere solo de juegos, es poner
`filter: true` a Xataka y una lista de `filter_keywords`.

Actualizado el 10 de diciembre de 2026 a las 22:45: nueva portada de Hoy (rama `hoy-portada`).

## Hecho: «Hoy es…» y «Tal día como hoy» en la portada (rama `portada-dias-efemeride`)
- Recuadro a lo ancho arriba del todo en Hoy: a la izquierda el día internacional de hoy (o el próximo, si hoy no hay);
  a la derecha una efeméride con su año, en cursiva, con enlace a Wikipedia.
- Días: lista fija en `modules/hoy/dias_mundiales.yaml` (ONU, OMS y otros conocidos; dos móviles). Añadir uno = una línea.
- Efeméride: Wikipedia en español (todas las del día) + la selección editorial de la Wikipedia inglesa como señal
  de importancia. Reglas sin IA y sin coste: suben lo de alcance mundial y lo de fuera de Europa y EE. UU.; bajan
  ensayos nucleares, deporte, tomas de posesión rutinarias y lo de los últimos 10 años.
- Merges: desde el 10 dic los hace Claude solo; Pau no tiene que aprobar nada.

## Hecho: pestaña Costes en Finanzas (rama `pestana-costes`)
- Nueva subpestaña **Costes** dentro de Finanzas, al lado del radar. Es privada y solo tiene un botón que abre Cost Monitor en claude.ai.
- No va incrustada: Cost Monitor es un artefacto privado de claude.ai, necesita la sesión de Pau y claude.ai no deja meterlo en otra página. Tampoco se copia aquí, porque esta web es pública.
- Solo es una línea en `tabs.json` y una prueba en `tests/test_registry.py`.

## Hecho: portada de Hoy (rama `hoy-portada`)

| Pieza | Qué |
|---|---|
| Orden | Bolsa arriba (ancho completo) · El tiempo \| Próximo festivo y días especiales · Autobahn \| Euro · Alemania \| Berlín-Brandemburgo · España \| Madrid · Real Madrid |
| Bolsa | Entravision (EVC, NYSE, en $) primero; cada valor con cambio del día y de la semana (cierre frente al de hace 7 días; Yahoo con `range=1mo`) |
| Calendario | Cuenta atrás al próximo festivo de Brandemburgo (en español, con el nombre alemán) y hasta 6 días especiales en 45 días: Adviento, Nochebuena, Nochevieja, cambio de hora, carnaval, San Martín, Día de la Madre…, festivos solo de Berlín y vacaciones escolares de Brandemburgo (OpenHolidays API, sin clave) |
| Noticias | España y Madrid reutilizan las fuentes de sus pestañas (5 titulares, sin destacados); Real Madrid nuevo (`modules/hoy/realmadrid.yaml`: Marca, Mundo Deportivo y AS filtrado) |
| Service worker | `superapp-v10` |

Pruebas: `pytest` en verde (tests nuevos de semana, EVC, Pascua, Adviento, cambio de hora y días especiales), datos reales generados y capturas a 1440, 884 y 344 px sin errores ni desbordes.

Actualizado el 10 de diciembre de 2026 a las 21:30: Trabajo con Entravision, Moloco y AppLovin, y fotos en las noticias (rama `trabajo-empresas-fotos`).

## Hecho: empresas en Trabajo y fotos (rama `trabajo-empresas-fotos`)

| Pieza | Qué |
|---|---|
| Entravision, Moloco, AppLovin | Tres pestañas nuevas en Trabajo, una por empresa: lo que cuentan los medios (Bing News, Google News y prensa del sector filtrada). Detalle en `docs/FUENTES.md` |
| Fotos | Todas las pestañas de noticias y las listas de Hoy llevan foto: grande en el primer destacado, arriba en los otros dos (PC) o a la derecha (móvil), y miniatura en cada titular |
| Seguridad | La CSP deja cargar imágenes https de otros sitios (`img-src 'self' data: https:`); código y datos siguen saliendo solo de la web |
| Pipeline | Fuentes «agregadoras» (cada titular con su medio), `exclude_keywords`, `exclude_sources` y `latin_only` por pestaña |

Pruebas: `pytest` (más `tests/test_photos.py`), datos reales generados de todas las pestañas de noticias y capturas a 1440, 884 y 412 px de AppLovin, Moloco y SDKs: todas las fotos cargan y no hay errores.

Abierto: Moloco y Entravision salen con unas 5 fotos de 10 (sus noticias de Google News a menudo no aparecen en Bing). Moloco tiene pocas noticias propias: tira de los últimos 3 meses.

## Hecho: F3, Cerca de mí (rama `f3-calendario-cerca`)

| Pieza | Qué |
|---|---|
| Cerca de mí | Pasa a **pública** (decidido el 10 dic: solo lleva cultura de Berlín y Potsdam). Pestaña de noticias normal con 6 fuentes (`modules/cerca/sources.yaml`): Mit Vergnügen, rbb24 Kultur, Morgenpost Kultur, Tagesspiegel Kultur, Slow Travel Berlin y MAZ Potsdam filtrada (fuera el parte policial). Mira hasta 4 días atrás |
| Calendario | **Descartado** por Pau el 10 dic («no quiero Google Calendar, quítalo entero»): se quita la pestaña. No se creó nada en Google Cloud. La sección Personal queda solo con Cerca de mí |

Pruebas: `pytest` en verde y capturas de Cerca de mí en Chrome.

## Hecho: SA-5000 retirado (10 dic, 18:10)

Pau pidió volver a la app de antes del Hi-Fi. La principal ya lo era desde el PR #18 (mismo `index.html` que antes del SA-5000). Ahora además `/superapp/sa5000/` solo abre la app principal, se quitan la página, sus tests, la herramienta de capturas y la letra Archivo, y el service worker sube a `superapp-v6` para borrar copias viejas en los dispositivos. El SA-5000 completo sigue en git (commit `7d03c4f`). Se borró el artefacto «Superapp SA-5000» de Claude y hay uno nuevo, «Superapp», con la app de ahora (copia con los datos del día, no se actualiza).

## Hecho: la actualización de cada mañana (PR #11 y #12)

GitHub no lanzó la pasada programada del 10 dic (ni una desde que existe el repo; le pasa a repos nuevos). Ahora hay cuatro intentos por la mañana (04:41, 05:37, 06:23 y 07:13 en Berlín en invierno) y una red a las 16:17. Solo construye el primero que llega; los demás ven que los datos ya son de hoy y no hacen nada. Ese día se lanzó a mano y la app quedó al día.

## Hecho: SA-5000 en `/superapp/sa5000/` (PR #13 a #16)

| Fase | Qué |
|---|---|
| F1 | Hoy: previo, medidores, sintonizador y ficha, en PC, Fold abierto y Fold plegado |
| F2 | Leer (fichas por pestaña e índice) y Radio (dial largo y 28 emisoras) |
| F3 | Radar (monitor con el radar y mercados) y Agenda (reloj, tiempo, festivo, privadas solo con su nota) |
| F4 | Acabado negro sin destello, aviso de datos viejos, apertura sin conexión, QA independiente |

Pruebas: `pytest` (lógica en Node y página en Chrome con Playwright, que en GitHub se saltan), capturas en 1440, 884 y 412 px en los dos acabados, crítica de Gemini en cada fase y una revisión QA independiente.

## Pendiente y decisiones abiertas

- PR #17 puso el SA-5000 como principal; a las 17:50 Pau pidió volver: «me gusta pero no es útil». La principal volvió a Calma Nórdica (PR #18) y a las 18:10 el SA-5000 quedó retirado del todo.
- Refresco de la mañana (10 dic, 19:10): tres intentos antes de las 06:30 de Berlín (04:41, 05:17, 05:53; más 07:13 y 16:17). Cada intento lanza primero el radar de Finanzas (`cfo-app-html5`, solo se le pide ejecutar su daily-refresh) y luego la superapp. Necesita el secreto `RADAR_TOKEN`. Hasta el 10 dic ninguno de los dos repos había corrido nunca por horario: comprobar el 11 dic a las 06:35.
- El radar (`cfo-app-html5`) no publica `data/latest.json`: su página se queda cargando. Se arregla en ese repo.
- Sin probar: Safari, Samsung Internet, los dispositivos reales y las emisoras reales.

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
| Calendario | Descartado (10 dic) |
| Cerca de mí | Pública (10 dic) |
| Estilo | Calma Nórdica, siempre en claro con modo noche opcional (10 de diciembre). Antes: Editorial y luego Modular |
| Tiempo en Hoy | Berlín (la web es pública) |
| Autobahn en Hoy | A10, A100 y A111 |
| Radio | Boceto aprobado el 9 de diciembre. URLs oficiales antes que copias. hls.js alojado en el repo, no en un CDN |

## Decisiones abiertas

1. ~~**Cerca de mí**~~ (resuelto el 10 dic: pública).
2. **Índices de bolsa en Hoy** (DAX, IBEX, S&P 500): Stooq dejó de servirlos gratis (404 el 9 de diciembre). Opciones: una clave gratuita (Twelve Data o Alpha Vantage, en GitHub Secrets) o dejarlos solo en Finanzas.
3. **Resultados de LaLiga**: football-data.org pide una clave gratuita. Deporte ya tiene noticias; la tabla y los partidos esperan a esa clave.
5. **Hora del job**: 04:37 UTC (05:37 en Berlín en invierno, 06:37 en verano). ¿Quieres una segunda pasada por la tarde?
6. ~~**Europa FM**~~ (resuelto: cambiada por Cadena Dial): su stream oficial está bloqueado fuera de España. Hay copias no oficiales en Radio Browser; no se usan. ¿La cambiamos por otra emisora (por ejemplo Cadena Dial o Melodía FM) o se queda por si suena desde Alemania?
7. **Logos de RTVE**: RNE, Radio 3 y Radio Clásica usan el favicon de rtve.es, que se ve algo borroso. RTVE no publica un icono mejor; se podría poner uno a mano con `logo`.
8. ~~**Seguridad antes del Calendario (F3)**~~ (ya no aplica: no hay Calendario): para hls.js la página puede pedir datos a cualquier web https (`connect-src https:`). Hoy no guarda nada privado, así que es aceptable; antes de meter el login de Google conviene cerrarlo (por ejemplo, quitar hls.js si solo hace falta en Firefox).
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
