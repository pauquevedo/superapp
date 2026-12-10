# Diseño de la Superapp

## SA-5000 (retirado el 10 dic 2026; fue principal de 17:15 a 17:50)

Retirado a las 18:10 a petición de Pau: quiere la app de antes del Hi-Fi. `/superapp/sa5000/` solo abre la app principal. El código completo sigue en el historial de git (commit `7d03c4f`, PR #13 a #16) y se puede recuperar en un PR.

Elegido por Pau el 10 de diciembre. La superapp como un equipo hi-fi de la serie 5000 de Yamaha (homenaje, sin su logo, nombre ni letra): frontal de aluminio cepillado, laterales negro piano, mandos de barra, teclas de piano, dos medidores de aguja tras un cristal y una ficha blanca con los titulares. Brief completo: `docs/superpowers/specs/2026-12-10-sa5000-design.md`. Plan: `docs/superpowers/plans/2026-12-10-sa5000.md`.

| Aparato | Qué hace |
|---|---|
| Previo | ENTRADA (Hoy, Leer, Radio, Radar, Agenda), TITULARES (Todo, Alemania, España, Trabajo, Ocio), luces (lluvia, Autobahn, avisos DWD, datos de hoy), VOLUMEN, ESTADO, NOCHE, ACTUALIZAR |
| Etapa | Medidores de −2 % a +2 %; MEDIDOR alterna DAX y S&P 500 con IBEX 35 y Euro Stoxx 50 |
| Sintonizador | Las emisoras de radio.json, presintonías RNE, SER, DLF y radioeins, SINTONÍA, DIRECTO; en Radio se amplía con un dial largo |
| Monitor (Radar) | La página del radar del ciclo de la IA, que se carga solo al entrar |
| Reloj (Agenda) | Hora, fecha y próximo festivo |
| Ficha | Siempre blanca, también de noche: resumen y titulares, lectura por pestañas, emisoras, mercados o agenda |

Reglas: cada mando hace algo de verdad; letra Archivo servida desde `assets/fonts/`; acabado negro con NOCHE (se recuerda en cada dispositivo); la radio nunca suena sola; mismas reglas de seguridad que la app actual. Tamaños: PC desde 1200 px, Fold abierto (previo compacto), Fold plegado (el volumen pasa al sintonizador).

Pau volvió a Calma Nórdica el 10 dic a las 17:50: «me gusta pero no es útil». La app principal sigue con Calma Nórdica, descrita abajo.

---

## Calma Nórdica (app actual en `/superapp/`)

Elegido por Pau el 9 de diciembre de 2026 (referencias: Things 3, iA Writer y Apple Weather). Sustituye al diseño Modular, el de paneles de colores. Este documento manda sobre el aspecto de todas las pestañas, también las que vengan.

## La idea en una línea

Papel claro, tarjetas blancas con un filete finísimo y mucho aire. El color solo aparece cuando dice algo: el tiempo que hace, si la bolsa sube o baja, el estado de una carretera o en qué sección estás.

**Siempre en claro** (decidido el 10 de diciembre, al ver en la tablet el modo oscuro automático casi negro). La app ya no copia el modo oscuro del dispositivo, y `color-scheme: only light` impide que el navegador la oscurezca por su cuenta. Para la noche hay un **modo noche opcional**: el botón de la luna en la cabecera lo activa en ese dispositivo y lo recuerda. Usa una paleta pizarra suave, no negra.

## Principios

1. **El color informa, no decora.** Solo llevan color el tinte del tiempo, las insignias de la bolsa, los escudos de la Autobahn, los puntos de estado y los pequeños acentos de cada sección.
2. **La interfaz se calla y los datos hablan.** La cabecera y la navegación van en gris y translúcidas. Las cifras y los titulares van en tinta.
3. **Una sola pieza memorable:** la tarjeta del tiempo, con su icono, su tinte según el cielo y la barra de temperaturas. Todo lo demás es sobrio.
4. **Cifras en columna.** Todos los números usan `tabular-nums` y el signo menos de verdad (−).
5. **Tranquila cuando todo va bien.** La línea de estado es gris claro; si algo falla, se oscurece y lo dice.
6. **Movimiento mínimo.** Solo al pulsar (120 ms) o al abrir un desplegable. Nada si el sistema pide menos movimiento.

## Color

| Token | Claro (siempre) | Noche (opcional) | Uso |
|---|---|---|---|
| `--bg` | `#F6F6F4` | `#1B2026` | Fondo (alabastro cálido / pizarra polar) |
| `--card` | `#FFFFFF` | `#242A31` | Tarjetas |
| `--card-subtle` | `#F0F0EC` | `#2D343C` | Superficies secundarias (métricas del tiempo, insignias neutras) |
| `--ink` | `#18181B` | `#ECEFF3` | Texto principal |
| `--ink-2` | `#686870` | `#AEB6C1` | Texto secundario |
| `--ink-3` | `#9A9AA3` | `#828C99` | Horas, fuentes de los titulares, pies de tarjeta y estado cuando todo va bien. Nunca para datos ni enlaces (contraste 2,8:1 sobre blanco) |
| `--rule` | `rgba(24,24,27,.08)` | `rgba(255,255,255,.08)` | Bordes y separadores |
| `--shadow` | `0 1px 2px rgba(16,24,40,.04), 0 6px 18px rgba(16,24,40,.045)` | `0 1px 2px rgba(0,0,0,.25), 0 6px 18px rgba(0,0,0,.16)` | Sombra de las tarjetas (un punto más de relieve que el brief, para que el papel "flote") |
| `--ok` / `--ok-bg` | `#15803D` / 10 % | `#4ADE80` / 14 % | Sube, correcto, en directo |
| `--warn` / `--warn-bg` | `#B45309` / 10 % | `#FBBF24` / 14 % | Aviso |
| `--bad` / `--bad-bg` | `#B91C1C` / 10 % | `#F87171` / 14 % | Baja, error, aviso grave |

Colores con significado propio:

| Para | Color |
|---|---|
| Escudo de la Autobahn | `#1D4ED8` con texto blanco y filete blanco interior, como las señales |
| Sol y rayos (iconos) | `#F59E0B` |
| Gotas de lluvia (iconos) | `#3B82F6` |
| Nieve y granizo (iconos) | `#38BDF8` |
| Barra de temperaturas | degradado `#60A5FA` → `#FBBF24` (frío → templado) |
| Foco del teclado | `#2563EB` en claro, `#7DB4F5` de noche |

**Colores de sección:** siguen en `tabs.json` (`groups`, campos `color` y `color_dark`). Aparecen solo como punto de 6 px en la pastilla de la sección, como tinte al 12 % de la subpestaña activa y de la etiqueta "Llega en F3" (16 % de noche, con el tono claro), en la fuente de los titulares destacados y en el punto de las listas de noticias de Hoy. El texto sobre su propio tinte lleva un 20 % de tinta (`color-mix(in srgb, var(--sec-text) 80%, var(--ink))`), para pasar de 4,5:1 en todas las secciones.

**Tinte del tiempo** (un cielo suave de arriba a abajo sobre el blanco de la tarjeta; 13–15 % arriba en claro, 18 % de noche):

| Clase | Cuándo (texto del DWD, sin acentos) | Tono |
|---|---|---|
| `wx--rain` | lluvia, chubascos, llovizna | azul pizarra |
| `wx--sun` | despejado, soleado, intervalos de sol | ámbar cálido |
| `wx--snow` | nieve, aguanieve | azul hielo |
| `wx--storm` | tormentas, granizo | índigo grisáceo |
| `wx--cloud` | nublado, niebla, viento y cualquier otro | gris neutro |

## Tipografía

- **Newsreader** (alojada en el repo, sin fuentes nuevas): la marca, los títulos de sección, los titulares y las cifras grandes (temperatura, cuenta atrás del festivo, índices y cambios del euro).
- **Sans del sistema**: interfaz, etiquetas, horas y metadatos.
- Escala: metadatos 0,78 rem · secundario 0,875 rem · título de tarjeta 0,94 rem (seminegrita) · titular de lista 1,06 rem · titular lateral 1,2 rem · valores 1,2–1,6 rem · mínima del tiempo 1,4 rem · marca 1,5 rem · título de sección 1,5–2 rem · titular destacado 1,5–2,25 rem · máxima del tiempo y cuenta atrás 2,75 rem.
- Nada en mayúsculas. Etiquetas cortas, en minúscula inicial.

## Forma y espacio

- Tarjeta: fondo `--card`, borde `1px solid var(--rule)`, radio 16 px, `--shadow`, relleno 1,25 rem.
- Radios: tarjetas 16 px · emisoras 14 px · métricas y avisos 10 px · logos 10 px · escudos 6 px · pastillas 999 px.
- Separación entre tarjetas: 14 px.
- Márgenes: `clamp(0.9rem, 4vw, 2.5rem)`. Ancho máximo 72 rem.
- Objetivos táctiles: botones del reproductor y emisoras, 44 px o más; botón de actualizar, 36 px con un halo invisible hasta 44; pastillas de sección, 36 px; subpestañas, desplegables y enlaces de tarjeta, unos 32 px (el brief pide subpestañas de 2 rem para no robar pantalla). Todo por encima de los 24 px que pide WCAG.

## Estructura de la pantalla

1. **Cabecera de una línea:** "superapp" en Newsreader 600 a 1,5 rem; a la derecha, la fecha en `--ink-2` y dos botones redondos (fondo tarjeta, filete, icono en tinta): la luna o el sol del modo noche, y actualizar.
2. **Navegación fija arriba**, translúcida (`backdrop-filter: blur(14px)`) y con un filete abajo:
   - **Secciones:** pastillas ligeras. En reposo, texto `--ink-2` y punto de 6 px con el color de la sección. La activa, fondo tarjeta, filete, sombra suave y texto en seminegrita. Las etiquetas reservan su ancho en negrita, así la fila no "salta".
   - **Subpestañas** (solo si la sección tiene más de una): 2 rem de alto; la activa, con el tinte de la sección y el texto en su color.
3. **Cabecera de sección:** título en Newsreader y descripción en `--ink-2`; en el móvil, más compacta.
4. **Línea de estado:** 0,78 rem, punto de 6 px. Si todo va bien, solo "Actualizado hoy a las 06:41." en `--ink-3`. Si algo falla, añade qué ha pasado y pasa a `--ink-2`.
5. **Contenido.**
6. **Reproductor:** tarjeta translúcida flotante abajo, en todas las pestañas mientras suena. En Radio, con anterior, siguiente y volumen; fuera de Radio, mini-pastilla con parar.

## Hoy: la rejilla bento

| Ancho | Columnas | Reparto |
|---|---|---|
| ≥ 900 px (escritorio) | 12 | El tiempo 5 + Autobahn 7 · Bolsa 6 + Euro 3 + Festivo 3 · Alemania 6 + Berlín y Brandemburgo 6 · Fuentes 12 |
| 640–899 px (Fold abierto, iPad) | 2 | El tiempo + Autobahn · Bolsa (las dos) · Euro + Festivo · las dos de noticias · Fuentes (las dos) |
| < 640 px (móvil, Fold plegado) | 1 | En el mismo orden |

Si un día llega un número impar de bloques de noticias, el último ocupa todo el ancho. Las tarjetas de una fila se igualan en alto y su pie (fuente y fecha) queda abajo, alineado con el de sus vecinas.

### El tiempo

- Cabecera: el lugar ("Berlín") y "DWD ↗" (los enlaces de tarjeta van en `--ink-2`).
- Héroe: icono SVG de 56 px (`weatherIcon(text, size)`), máxima a 2,75 rem y "/ mínima" a 1,4 rem en `--ink-2`, y debajo el estado ("Lluvia").
- Barra de 6 px: el rango de hoy sobre la escala de hoy y mañana juntos.
- Tres métricas sobre `--card-subtle`, con la etiqueta en `--ink-2`: lluvia (mm), probabilidad (%) y **rachas** (km/h; el dato es la racha máxima, no el viento medio). Las tres salen siempre, con "–" si falta el dato. En las tarjetas más estrechas, "Probabilidad" se ve como "Prob." (el lector de pantalla sigue oyendo la palabra entera); con la letra del sistema muy grande, la cifra baja de línea antes que salirse.
- Mañana, en dos líneas compactas: mini-icono de 24 px, "Mañana" y su estado; a la derecha, mín. ▬ máx. (con la barra en la misma escala; sin barra en las tarjetas muy estrechas) y "mm / %" en `--ink-2`.
- Avisos del DWD: franja suave en ámbar, en rojo si el DWD los marca como graves o extremos, con el final escrito entero ("hasta mañana a las 02:00", "hasta el viernes a las 18:00").
- Iconos: sol, intervalos, nublado, lluvia, nieve (y aguanieve), tormenta, niebla, granizo y viento. Trazo de 1,75 px a 24 px, algo más fino en proporción a 56 px.

### Autobahn

Una fila por carretera: escudo azul de 3,2 rem con el número; sin avisos, punto verde y "Sin incidencias"; con avisos, punto ámbar (o rojo si es accidente, tráfico parado, peligro, corte o conductor kamikaze), el evento en negrita, el lugar y la dirección. Las obras van plegadas en "11 cierres por obras" y, si hay más de las que trae el JSON, termina con "Y 7 más en la web de la Autobahn". Pie: "Situación de hoy a las 06:41".

### Bolsa, Euro y Próximo festivo

- **Bolsa:** lista (nombre, cierre e insignia verde o roja con el cambio). En tarjetas anchas (Fold abierto, iPad), cuatro columnas; en pantallas de hasta unos 370 px (el Fold antiguo plegado), rejilla de 2 × 2 para que "EURO STOXX 50" quepa en una línea.
- **Euro:** par a la izquierda, valor en Newsreader a la derecha, y la fecha de referencia del BCE en el pie.
- **Próximo festivo:** la cuenta atrás grande ("16 días", "Mañana" u "Hoy"), el nombre, la fecha y "Calendario de Brandemburgo" en el pie.

### Noticias de Hoy y Fuentes

Dos tarjetas de 5 titulares: hora, titular en Newsreader y fuente. Fuentes: una barra de una línea ("Fuentes: respondieron 11 de 11"), plegada salvo que falle alguna. Dentro, cada fuente con su punto; si una falla, el motivo va debajo de su nombre, a todo lo ancho.

## Pestañas de noticias

Tres destacados: el principal a lo grande (en escritorio, 7 columnas con la fuente y el titular juntos al pie, como una portada) y dos laterales; debajo, una tarjeta con el resto (hora, titular, fuente) y la barra de fuentes. En el Fold abierto, el principal a todo lo ancho y los laterales en dos columnas; en el móvil, uno debajo de otro.

## Radio

Emisoras agrupadas por país (bandera, nombre y número), en tarjetas blancas con logo de 44 px, nombre en Newsreader y ciudad. La que suena lleva un aro en tinta y "En directo" con un punto verde; las caídas, el nombre en gris y el motivo en ámbar. Las tarjetas de una fila miden lo mismo.

## Componentes

| Componente | Cómo es |
|---|---|
| Tarjeta | Blanca, filete, radio 16 px, sombra mínima, título de 0,94 rem en seminegrita y enlace "Fuente ↗" en `--ink-3` |
| Insignia de cambio | Pastilla con fondo `--ok-bg` o `--bad-bg` y texto en su color; neutra en `--card-subtle` |
| Escudo | Azul Autobahn, texto blanco, filete blanco interior |
| Punto de estado | 6–8 px: verde correcto, ámbar aviso, rojo error |
| Desplegable | Chevron que gira 90° al abrir; resumen en `--ink-2` |
| Aviso | Franja de `--warn-bg` con borde fino y texto `--warn` |
| Vacío o error | Frase que dice qué pasa y, si sirve, un botón para actualizar |

## Estados que hay que diseñar siempre

Cargando · sin datos (cada tarjeta de Hoy dice "Sin datos de … en esta actualización") · sin conexión (datos guardados) · fuente caída · pestaña privada · llega en una fase futura.

## Pantallas probadas antes de entregar

344 px (pantalla exterior del Fold antiguo), 390 px (Fold plegado y móvil), 820–834 px (iPad), 884 px (Fold abierto), 1194 px (iPad apaisado) y 1440 px (escritorio), en claro con el dispositivo en claro y en oscuro (debe verse igual), y en modo noche.

## Para añadir una pestaña

Una línea en `tabs.json` con su `group`. El color, la posición y el aspecto los pone la sección; no hace falta tocar el diseño.
