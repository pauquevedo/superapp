# Radio

La pestaña 📻 Radio reproduce emisoras de España y Alemania en directo. La lista está en un solo archivo, que se puede editar desde la web de GitHub:

**`modules/radio/stations.config.json`**: una emisora por línea.

Una vez por semana (los lunes a las 04:37 UTC, o el primer día en que la última comprobación tenga más de 6 días), un job comprueba que cada emisora suena por https y actualiza `data/radio.json`, que es lo que lee la web. También se puede lanzar a mano (ver abajo). Sin IA, sin claves y sin coste.

Los logos se copian, en pequeño, dentro de `data/radio.json`. Así la web no llama a las webs de las emisoras: solo se conecta al audio cuando pulsas una.

## Qué lleva cada línea

```json
    {"name": "Cadena SER", "country": "ES", "city": "Madrid", "search": "Cadena SER", "url": "https://playerservices.streamtheworld.com/api/livestream-redirect/CADENASER.mp3"},
```

| Campo | Obligatorio | Qué es |
|---|---|---|
| `name` | sí | El nombre que sale en la tarjeta |
| `country` | sí | Código de dos letras: `ES` (España) o `DE` (Alemania). Otro código crea su propia sección |
| `city` | sí | La ciudad que sale debajo del nombre |
| `search` | sí | Cómo se llama en [Radio Browser](https://www.radio-browser.info/): de ahí salen el logo y, si no pones `url`, el stream |
| `url` | no | La dirección oficial del stream. Tiene que empezar por `https://`. Si no la pones, el job elige la mejor de Radio Browser |
| `home` | no | La web oficial de la emisora (`https://…`). Si la pones, el logo sale de ahí |
| `logo` | no | La dirección de un logo concreto (`https://…`), si quieres forzar uno |

Lo más sencillo es poner solo los cuatro obligatorios: el job busca el stream y el logo.

## Añadir una emisora

1. Abre https://github.com/pauquevedo/superapp/blob/main/modules/radio/stations.config.json
2. Arriba a la derecha del archivo, pulsa el **lápiz** (al pasar el ratón dice "Edit this file").
3. Copia una línea de emisora entera, pégala debajo y cambia `name`, `country`, `city` y `search`. Borra `url` y `home` si no los sabes. Por ejemplo:

   ```json
       {"name": "Cadena Dial", "country": "ES", "city": "Madrid", "search": "Cadena Dial"},
   ```

4. **Las comas:** cada línea de emisora acaba en coma, **menos la última** de la lista, que no la lleva.
5. Pulsa el botón verde **"Commit changes..."** (arriba a la derecha).
6. En la ventana que sale, deja marcada la opción **"Commit directly to the main branch"** y pulsa **"Commit changes"**.
7. Lanza el job a mano para que aparezca ya (siguiente apartado). Si no, aparecerá el lunes.

**Deberías ver:** en la web, la emisora nueva en su sección con su logo. Si sale en gris con "No disponible ahora", el job no ha encontrado un stream que suene: busca la dirección oficial y ponla en `url`.

## Quitar una emisora

1. Abre el archivo y pulsa el **lápiz**, como arriba.
2. Borra la línea entera de esa emisora.
3. Si has borrado la última de la lista, quita la coma del final de la que ahora es la última.
4. **"Commit changes..."** → **"Commit directly to the main branch"** → **"Commit changes"**.
5. Lanza el job a mano (siguiente apartado).

## Lanzar el job a mano

1. Abre https://github.com/pauquevedo/superapp/actions
2. En la barra de la izquierda, pulsa **"superapp"**.
3. Encima de la lista de ejecuciones, a la derecha, pulsa **"Run workflow"**.
4. En el desplegable **"Branch"** deja **main** y pulsa el botón verde **"Run workflow"**.
5. Espera 2 o 3 minutos y recarga la web.

**Deberías ver:** la ejecución nueva con un círculo verde. Dentro, el paso **"pestaña radio"** lista cada emisora con `OK` o `XX` y el motivo.

## Si sale una cruz roja

| Dónde | Causa más probable | Qué hacer |
|---|---|---|
| Paso **"pestaña radio"** | El archivo no es JSON válido: casi siempre una coma de más o de menos | Arriba del todo sale el aviso con la línea. Corrige la coma y vuelve a guardar |
| Paso **"pestaña radio"** | Una `url`, `home` o `logo` que no empieza por `https://`, o falta un campo | El aviso dice qué emisora y qué falta |

Un error en la lista solo afecta a la Radio: la web sigue con la última lista buena y las demás pestañas se actualizan igual. Si Radio Browser no responde un día, no pasa nada: se usan las URLs fijas y lo de la semana anterior.

## Qué ves en la web

| En la tarjeta o la barra | Qué significa |
|---|---|
| ● En directo | Está sonando |
| Cargando… | Conectando con la emisora |
| En pausa | Pausada. Al seguir, si han pasado más de 30 s, vuelve al directo |
| No disponible ahora | En la última comprobación no sonó. Puedes tocarla igual, por si ha vuelto |
| Bloqueada fuera de su país | La emisora solo emite para su país (respuesta "HTTP 451") |
| No disponible, prueba otra | No ha arrancado en 15 s, o se ha cortado y no ha vuelto tras 3 intentos |
| Sin https: no suena aquí | La emisora solo emite sin cifrar, y una web https no puede reproducirla |

La app recuerda la última emisora y el volumen, pero nunca empieza a sonar sola.

## Lo que hay que saber

- **Título de la canción:** no sale. Los servidores de estas emisoras no dejan que un navegador lea el título del stream, así que solo se ve el nombre de la emisora.
- **Europa FM:** su stream oficial solo funciona desde España (responde "HTTP 451"), así que el 9 de diciembre se cambió por Cadena Dial.
- **Logo propio:** si el logo de una emisora sale borroso, guarda un PNG cuadrado en `modules/radio/logos/` (por ejemplo `logos/rne.png`) y ponlo en el campo `"logo"` de esa emisora.
- **Si se corta** (cambio de red, fallo del servidor), la radio vuelve a conectar sola hasta 3 veces antes de avisar.
- **Emisoras con HLS** (COPE, Cadena 100, Rock FM): en Chrome de PC y en Firefox se usan con hls.js, que va dentro del repo (`assets/vendor/`, licencia Apache 2.0). En Safari y en Android, el navegador las reproduce solo.
- **Podcasts:** previstos para una fase 2, todavía sin construir (ver `docs/ESTADO.md`).
