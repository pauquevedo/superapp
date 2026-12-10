# Fuentes verificadas

Probadas el 8 y el 9 de diciembre de 2026 desde la sesión de Claude: cada feed respondió, traía titulares de esos días y cada titular tenía su enlace.
Solo se muestra titular, fuente, hora y enlace, nunca el texto. Los términos de cada medio no se han leído uno a uno.

## AdTech (en uso, `modules/adtech/sources.yaml`)

| Fuente | Feed | Peso | Filtro |
|---|---|---|---|
| AdExchanger | https://www.adexchanger.com/feed/ | 1.0 | no |
| ExchangeWire | https://www.exchangewire.com/feed/ | 1.0 | no |
| Digiday | https://digiday.com/feed/ | 0.9 | no |
| VideoWeek | https://videoweek.com/feed/ | 0.9 | no |
| TVREV | https://www.tvrev.com/news?format=rss | 0.8 | no |
| PPC Land | https://ppc.land/rss/ | 0.7 | sí |
| Ad Age | https://adage.com/arc/outboundfeeds/rss/ | 0.6 | sí |
| Adweek | https://www.adweek.com/feed/ | 0.6 | sí |
| TV Technology | https://www.tvtechnology.com/rss.xml | 0.5 | sí |

Descartadas: MobileDevMemo (feed vacío), Business of Apps (HTTP 403), AdMonsters (sin publicar desde abril de 2026), StreamTV Insider (desde octubre), MediaPost (403), The Drum (404), Mobile Marketing Magazine (desde octubre).

## Gaming profesional (en uso, `modules/gaming-pro/sources.yaml`)

| Fuente | Feed |
|---|---|
| GamesIndustry.biz | https://www.gamesindustry.biz/feed |
| Game Developer | https://www.gamedeveloper.com/rss.xml |
| PocketGamer.biz | https://www.pocketgamer.biz/rss/ |
| MobileGamer.biz | https://mobilegamer.biz/feed/ |
| GamesBeat | https://gamesbeat.com/feed/ |
| Naavik | https://naavik.co/feed/ |
| Deconstructor of Fun | https://www.deconstructoroffun.com/blog?format=rss |
| 80 Level | https://80.lv/feed/ |

## Juegos (sección propia desde el 11 dic 2026, una subpestaña por fuente o plataforma)

Comprobadas el 11 de diciembre de 2026. En Nintendo, PC, PlayStation y Xbox, Vandal, 3DJuegos y Eurogamer.es entran
filtradas: solo sus titulares con alguna palabra de la plataforma (`filter_keywords` de cada módulo).

| Subpestaña | Fuente | Feed |
|---|---|---|
| Xataka | Xataka (entera) | https://www.xataka.com/feedburner.xml |
| Xataka | VidaExtra | https://www.vidaextra.com/feedburner.xml |
| IGN | IGN España | https://es.ign.com/feed.xml |
| IGN | IGN | https://feeds.feedburner.com/ign/all |
| Nintendo | Nintenderos | https://www.nintenderos.com/feed/ |
| Nintendo | Nintendo Life | https://www.nintendolife.com/feeds/latest |
| Nintendo | My Nintendo News | https://mynintendonews.com/feed/ |
| PC | PC Gamer | https://www.pcgamer.com/rss/ |
| PC | Rock Paper Shotgun | https://www.rockpapershotgun.com/feed |
| PC | PCGamesN | https://www.pcgamesn.com/mainrss.xml |
| PC | Steam | https://store.steampowered.com/feeds/news/ |
| PlayStation | PlayStation Blog ES | https://blog.es.playstation.com/feed/ |
| PlayStation | Push Square | https://www.pushsquare.com/feeds/latest |
| PlayStation | PlayStation Blog | https://blog.playstation.com/feed/ |
| Xbox | Xbox Wire | https://news.xbox.com/en-us/feed/ |
| Xbox | Pure Xbox | https://www.purexbox.com/feeds/latest |
| Xbox | Windows Central (Xbox) | https://www.windowscentral.com/feeds/tag/xbox |
| Xbox | XboxEra | https://www.xboxera.com/feed/ |
| Nintendo, PC, PS, Xbox | Vandal, 3DJuegos, Eurogamer.es (filtradas) | ver arriba en la tabla antigua |

| Juegos móviles | Pocket Gamer | https://www.pocketgamer.com/rss/ |
| Juegos móviles | Pocket Gamer Biz | https://www.pocketgamer.biz/rss/ |
| Juegos móviles | Mobile Gamer | https://www.mobilegamer.biz/feed/ |
| Juegos móviles | Gaming on Phone | https://www.gamingonphone.com/feed/ |
| Juegos móviles | Hobby Consolas (filtrada) | https://www.hobbyconsolas.com/rss/ |
| Juegos móviles | Vandal y 3DJuegos (filtradas) | ver arriba |

Descartadas: Toucharcade (403), 148Apps (sin entradas), www.ign.com/rss y feeds.ign.com (403), la categoría de videojuegos de Xataka (no tiene feed),
nintendo.com/es-es (sin RSS).

## SDKs (en uso, `modules/sdks/sources.yaml`)

| Fuente | Feed |
|---|---|
| Android Developers Blog | https://android-developers.googleblog.com/feeds/posts/default |
| Apple Developer News | https://developer.apple.com/news/rss/news.rss |
| Google Ads & Commerce blog | https://blog.google/products/ads-commerce/rss/ |
| IAB Tech Lab | https://iabtechlab.com/feed/ |
| Unity blog | https://unity.com/blog/rss |
| Godot | https://godotengine.org/rss.xml |

Por verificar desde GitHub Actions (desde la sesión de Claude dan 403): versiones publicadas de `googleads/googleads-mobile-unity`, `googleads/googleads-mobile-flutter`, `AppLovin/AppLovin-MAX-Unity-Plugin`, `prebid/prebid-mobile-android` y `prebid/prebid-mobile-ios` (`https://github.com/<repo>/releases.atom`).
Descartadas: Google Ads Developer Blog (se ha mudado), blog de Flutter en Medium (sin publicar desde julio), Apple Developer releases (503).

## Política (en uso: `modules/politica-es/` y `modules/politica-de/`, una pestaña por país)

| Fuente | Feed |
|---|---|
| El País, España | https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/espana/portada |
| El Mundo, España | https://e00-elmundo.uecdn.es/elmundo/rss/espana.xml |
| ABC, España | https://www.abc.es/rss/2.0/espana/ |
| elDiario.es, Política | https://www.eldiario.es/rss/politica/ |
| El Confidencial, España | https://rss.elconfidencial.com/espana/ |
| tagesschau, Inland | https://www.tagesschau.de/inland/index~rss2.xml |
| Spiegel, Politik | https://www.spiegel.de/politik/index.rss |
| FAZ, Politik | https://www.faz.net/rss/aktuell/politik/ |
| Zeit, Politik | https://newsfeed.zeit.de/politik/index |
| DW, Germany (inglés) | https://rss.dw.com/rdf/rss-en-ger |

Mezcla de líneas editoriales a propósito. Descartada: RTVE (feed congelado en 2022).

## Noticias de España (en uso, `modules/espana/sources.yaml`)

| Fuente | Feed |
|---|---|
| El País | https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/portada |
| El Mundo | https://e00-elmundo.uecdn.es/elmundo/rss/portada.xml |
| ABC | https://www.abc.es/rss/2.0/portada/ |
| elDiario.es | https://www.eldiario.es/rss/ |
| 20minutos | https://www.20minutos.es/rss/ |
| La Vanguardia | https://www.lavanguardia.com/rss/home.xml |
| Europa Press | https://www.europapress.es/rss/rss.aspx?ch=00066 |

## Noticias de Madrid (en uso, `modules/madrid/sources.yaml`)

| Fuente | Feed |
|---|---|
| Telemadrid | https://www.telemadrid.es/rss/ |
| El País, Madrid | https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/espana/subsection/madrid |
| El Mundo, Madrid | https://e00-elmundo.uecdn.es/elmundo/rss/madrid.xml |
| ABC, Madrid | https://www.abc.es/rss/2.0/espana/madrid/ |
| 20minutos, Madrid | https://www.20minutos.es/rss/madrid/ |
| Europa Press, Madrid | https://www.europapress.es/rss/rss.aspx?ch=00136 |
| elDiario.es, Madrid | https://www.eldiario.es/rss/madrid/ |

Descartadas: Madridiario y Somos Madrid (feeds vacíos).

## Deporte (en uso, `modules/deporte/sources.yaml`): Real Madrid y LaLiga, tenis, MotoGP y esports

| Tema | Fuente | Feed |
|---|---|---|
| Real Madrid | Marca | https://e00-marca.uecdn.es/rss/futbol/real-madrid.xml |
| Real Madrid | Mundo Deportivo | https://www.mundodeportivo.com/rss/futbol/real-madrid.xml |
| Fútbol | AS | https://feeds.as.com/mrss-s/pages/as/site/as.com/section/futbol/portada |
| Tenis | AS | https://feeds.as.com/mrss-s/pages/as/site/as.com/section/tenis/portada |
| MotoGP | Marca | https://www.marca.com/rss/motor/motogp.xml |
| MotoGP | Motorsport.com | https://www.motorsport.com/rss/motogp/news/ |
| MotoGP | Crash.net | https://www.crash.net/rss/motogp |
| Esports | Marca | https://www.marca.com/rss/esports.xml |
| Esports | Esports Insider | https://esportsinsider.com/feed |
| Esports | HLTV | https://www.hltv.org/rss/news |

Resultados y calendario de LaLiga: football-data.org, con clave gratuita (pendiente). Descartadas: BBC Sport tenis (el 9 de diciembre colaba promos que no eran deporte), sección MotoGP antigua de Marca (`e00-marca…/motogp.xml`, parada en 2025), Marca tenis (parada en noviembre), AS esports (sin feed), Punto de Break (vacío), ATP (403).

## Radio (en uso, `modules/radio/stations.config.json`)

28 emisoras con su URL oficial, probadas el 9 de diciembre de 2026 desde la sesión de Claude. El job las vuelve a probar cada lunes.

| Proveedor | Emisoras |
|---|---|
| ARD (rndfnk.com, sslstream.dlf.de, icecast de WDR, SWR y NDR) | RNE, Radio 3, Radio Clásica (RTVE distribuye por la misma red), Deutschlandfunk, DLF Kultur, DLF Nova, radioeins, rbb 88.8, Antenne Brandenburg, Inforadio, Fritz, radio3, 1LIVE, Bayern 3, SWR3, NDR 2 |
| Triton (streamtheworld) | Cadena SER, Los40 (PRISA), RAC1, Onda Cero (Atresmedia, AAC) |
| Flumotion | COPE, Cadena 100, Rock FM (HLS), esRadio (mp3) |
| Otros oficiales | Catalunya Ràdio (CCMA), Klassik Radio, Kiss FM (cires21), Cadena Dial (Prisa) |

Catálogo y logos: Radio Browser (de1, nl1, at1), sin clave. Bloqueada fuera de España: Europa FM (HTTP 451 y 403). Kiss FM cortaba la conexión desde la sesión de Claude, pero desde GitHub suena. Descartadas: copias no oficiales de Radio Browser (mirrors), los mp3 de COPE, Cadena 100 y Rock FM (rechazan a veces la conexión segura) y la ruta `rbb/radio3` (404; radio3 sigue en la de rbbKultur).

## Hoy (en uso, `modules/hoy/`)

| Qué | Fuente |
|---|---|
| Alemania | tagesschau: https://www.tagesschau.de/index~rss2.xml · DW: https://rss.dw.com/rdf/rss-en-top · The Local: https://feeds.thelocal.com/rss/de |
| Berlín y Brandemburgo | rbb24: https://www.rbb24.de/aktuell/index.xml/feed=rss.xml y https://www.rbb24.de/politik/index.xml/feed=rss.xml |
| Tiempo y avisos | Bright Sky, datos abiertos del DWD: https://api.brightsky.dev (sin clave) |
| Autobahn | API de Autobahn GmbH: https://verkehr.autobahn.de/o/autobahn/ (sin clave) |
| Cambio de divisas | BCE: https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml · Frankfurter: https://api.frankfurter.dev |
| Festivos | Nager.Date: https://date.nager.at |

En uso: tagesschau, DW, The Local, rbb24, Bright Sky, Autobahn, BCE y Nager.Date. Sin usar: Frankfurter (el BCE basta) y Open-Meteo (Bright Sky basta).
Descartada: Stooq para índices de bolsa (el 9 de diciembre la descarga da 404 o corta la conexión).

## Cerca de mí (en uso desde F3, `modules/cerca/`): Berlín y Potsdam, ocio y cultura

Pública desde el 10 de diciembre de 2026 (solo lleva cultura y planes de Berlín y Potsdam, nada personal).

| Fuente | Feed | Nota |
|---|---|---|
| Mit Vergnügen | https://mitvergnuegen.com/feed/ | Planes y listas del mes; publica poco |
| rbb24 Kultur | https://www.rbb24.de/kultur/index.xml/feed=rss.xml | |
| Berliner Morgenpost Kultur | https://www.morgenpost.de/kultur/rss | |
| Tagesspiegel Kultur | https://www.tagesspiegel.de/contentexport/feed/kultur | |
| Slow Travel Berlin | https://www.slowtravelberlin.com/feed/ | En inglés; publica poco |
| MAZ Potsdam | https://www.maz-online.de/arc/outboundfeeds/rss/category/lokales/potsdam/ | Filtrada: solo titulares de cultura y ocio (fuera el parte policial) |

Descartadas (10 dic): berlin.de (410), visitBerlin y potsdam.de (404), tip Berlin y Museumsportal (403), Exberliner, SMB y Kulturprojekte (feed vacío), Berlin Loves You (startups, no planes), Berliner Zeitung (feed general).

## Bolsa (pestaña Hoy)

Yahoo Finance, datos diarios de gráfico (`query1.finance.yahoo.com/v8/finance/chart`), sin clave: DAX, IBEX 35, EURO STOXX 50 y S&P 500. No es una API oficial; Stooq dejó de servir CSV en diciembre de 2026. Si falla, el panel lo dice y nada más se rompe.


## Trabajo → Entravision, Moloco y AppLovin (desde el 10 dic 2026, `modules/<empresa>/`)

Todo lo que cuentan los medios sobre cada empresa. Mira la última semana y, si no salen 10, hasta 3 meses atrás.

| Fuente | Qué da |
|---|---|
| Bing News (dos búsquedas: lo más reciente y la última semana) | Enlace directo al artículo, medio y foto. `https://www.bing.com/news/search?q="<Empresa>"&format=rss` |
| Google News (y en español para Entravision) | Más medios, pero enlaza a través de Google y sin foto: se busca el mismo titular en Bing para sacar el enlace directo y la foto |
| AdExchanger, Digiday, PocketGamer.biz, MobileGamer.biz | Solo titulares que nombran a la empresa |

Filtros: fuera las fichas de bolsa («stock price, news, quote»…), las webs de cotizaciones (MarketScreener, StockTitan, Kalkine…) y los titulares en chino, coreano o japonés. Moloco además excluye «Le Moloco», una sala de conciertos francesa.

## Fotos de las noticias (todas las pestañas de noticias y Hoy, desde el 10 dic 2026)

`pipeline/photos.py`. Para cada titular elegido: la foto del feed (media:content, enclosure, `<img>`, Bing); si no trae, la `og:image` del artículo; si el enlace es de Google News, la del mismo titular en Bing. Los 3 destacados cambian la miniatura pequeña de Bing por la foto del artículo. Solo se guarda la dirección (https); la página la carga del medio sin decir desde dónde (`referrerpolicy=no-referrer`) y, si falla, la quita. Con la misma noticia en dos medios gana la que tiene foto. Prueba del 10 dic: 10 de 10 con foto en todas las pestañas de noticias salvo Entravision y Moloco (unas 5 de 10: muchas de sus noticias son de Google News sin pareja en Bing).
