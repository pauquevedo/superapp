# Diseño de la Superapp: Modular

Elegido por Pau el 9 de diciembre de 2026 (dirección C). Este documento manda sobre el aspecto de todas las pestañas, también las que vengan.

## La idea en una línea

Una estantería modular mid-century: paneles de color con datos grandes, papel cálido para leer, formas redondeadas y cada sección con su color. Se sabe dónde estás sin leer nada.

## Principios

1. **Datos en paneles de color, lectura sobre papel.** Las cifras (tiempo, tráfico, euro, festivo) van en paneles de color sólido con números grandes en serif. Los titulares van sobre tarjetas de papel claro, en serif.
2. **Un color por sección, siempre el mismo.** El color dice dónde estás: la pastilla activa de la subpestaña, la etiqueta de las tarjetas y el borde de la emisora que suena.
3. **Poco texto de interfaz.** Etiquetas cortas, en minúscula inicial, nunca en mayúsculas.
4. **Una sola pieza oscura:** el reproductor de radio, una pastilla flotante abajo.
5. **Sin efectos.** Sin degradados ni sombras difusas. La profundidad la dan el color y el papel. Animación solo al pulsar (respuesta de 120 ms) y nada si el sistema pide menos movimiento.

## Color

| Token | Claro | Oscuro | Uso |
|---|---|---|---|
| `--bg` | `#EFEBE3` | `#171614` | Fondo, papel crudo |
| `--card` | `#FFFDF8` | `#23211E` | Tarjetas de lectura |
| `--ink` | `#22201C` | `#EDE8DF` | Texto y piezas oscuras |
| `--ink-2` | `#6E675C` | `#A89F92` | Texto secundario |
| `--rule` | `#DDD5C7` | `#36322D` | Filetes y bordes |
| `--chip` | `#E4DDD0` | `#2C2925` | Pastillas en reposo |

Colores de sección (en oscuro, un punto más claros):

| Sección | Color | Claro | Oscuro |
|---|---|---|---|
| Hoy | azul | `#2F6FA8` | `#5E97CC` |
| Radio | grafito | `#3A3732` | `#8C857A` |
| Finanzas | oro | `#9A6B0C` | `#E0B04A` |
| Noticias | verde | `#2E7D5B` | `#5FB08B` |
| Trabajo | naranja | `#B9531F` | `#EE8B57` |
| Personal | rubí | `#A8322D` | `#D86660` |

Los paneles de datos de Hoy usan colores por tipo de dato: tiempo azul, Autobahn naranja, euro oro, festivo verde. El texto sobre los paneles siempre es blanco; los paneles usan siempre el color de la columna "Claro", también en modo oscuro, porque así el contraste es ≥ 4,5:1 en todos (azul 5,3 · naranja 4,9 · oro 4,7 · verde 5,0 · rubí 6,7). La columna "Oscuro" es para texto y bordes de color sobre fondo oscuro.

## Tipografía

- **Newsreader** (alojada en el repo): marca, titulares, números grandes. Peso 500–650.
- **Sans del sistema**: interfaz, etiquetas y metadatos.
- Cifras siempre con `tabular-nums`.
- Escala: marca 1,6 rem · título de sección 1,9 rem · número de panel 2,8 rem · titular destacado 1,55 rem · titular 1,12 rem · texto 1 rem · etiqueta 0,8 rem.

## Forma y espacio

- Radios: paneles y tarjetas 16 px · pastillas 999 px · logos 10 px.
- Rejilla de paneles: 2 columnas en el Fold plegado, 4 en el Fold abierto y en escritorio; separación 10 px.
- Márgenes: `clamp(0.9rem, 4vw, 2.5rem)`. Ancho máximo 72 rem.
- Objetivos táctiles de 44 px como mínimo.

## Estructura de la pantalla

1. **Cabecera de una línea:** "superapp" en Newsreader, fecha corta y botón redondo de actualizar.
2. **Secciones:** fila de pastillas (Hoy, Radio, Finanzas, Noticias, Trabajo, Personal). La activa va en tinta.
3. **Subpestañas:** solo en secciones con más de una pestaña. Pastillas más pequeñas; la activa, en el color de la sección. Cada sección recuerda la última que abriste.
4. **Contenido.**
5. **Reproductor:** pastilla oscura flotante, con margen y esquinas redondas, en todas las pestañas mientras suena. En Radio se amplía con anterior, siguiente y volumen.

Las secciones y las subpestañas se quedan fijas arriba al hacer scroll. La cabecera no.

## Componentes

| Componente | Cómo es |
|---|---|
| Panel de dato | Bloque de color, etiqueta pequeña arriba, número grande en Newsreader, una línea de contexto |
| Tarjeta de titular | Papel, etiqueta de fuente en el color de la sección, titular en serif, hora |
| Destacado | Tarjeta que ocupa todo el ancho, titular a 1,55 rem |
| Lista de titulares | Tarjeta de papel con filas separadas por filetes |
| Emisora | Tarjeta de papel con logo de 46 px; la que suena, con borde de 2 px en grafito y "● En directo" |
| Estado | Punto de color y una frase: verde correcto, ámbar aviso, rojo error |
| Aviso vacío o de error | Frase que dice qué pasa y un botón para actualizar |

## Estados que hay que diseñar siempre

Cargando · sin datos · sin conexión (datos guardados) · fuente caída · pestaña privada · llega en una fase futura.

## Pantallas probadas antes de entregar

344 px (pantalla exterior del Fold antiguo), 390 px (Fold plegado y móvil), 884 px (Fold abierto) y 1440 px (escritorio), en claro y en oscuro.

## Para añadir una pestaña

Una línea en `tabs.json` con su `group`. El color, la posición y el aspecto los pone la sección; no hace falta tocar el diseño.
