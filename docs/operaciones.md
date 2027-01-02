# Operación diaria, incidencias y recuperación

## Flujos de GitHub Actions

| Flujo | Cuándo | Qué hace |
|---|---|---|
| `observatory.yml` | Todos los días a las 04:37 UTC (23:37 en Lima) y a las 17:17 UTC (12:17 en Lima, para que los avisos no lleguen a tener un día), al fusionar en `main` (salvo cambios solo en `.md` o `docs/`), al recibir `enso-refresh` (lo manda el recolector del Perú tras subir su copia; la consola de documentos tras cada subida; n8n, si se activa su aviso), a pedido del vigilante o a mano | Control de acceso → pipeline con datos en vivo → revisión corta del sitio ([qué puede frenar una publicación](#qué-puede-frenar-una-publicación)) → despliegue en GitHub Pages o Cloudflare Pages ([despliegue-cloudflare](despliegue-cloudflare.md)) y verificación del sitio en vivo, a la par del archivo de respuestas originales (solo en `main`) Cada bajada de una copia opcional tiene 3 minutos: si no llega, la edición sale sin ella y queda la incidencia |
| `despues-de-publicar.yml` | Al terminar cada corrida de `observatory.yml` en `main` | Sincroniza las incidencias con issues, avisa si la corrida falló y manda el correo; si se publicó, corre la suite entera sobre el sitio publicado y abre «[pruebas] El sitio se actualizó, pero hay pruebas que fallan» si algo no pasa. Si dos corridas terminan en desorden, vale el resultado de la más nueva. Va aparte para no tener esperando a la publicación siguiente |
| `pruebas-del-sitio.yml` | Lo llama `despues-de-publicar.yml` cuando hubo publicación | La suite entera sobre el sitio publicado: las unitarias en una máquina y el navegador en tres, a la vez |
| `watchdog.yml` | Cada 6 horas (minuto 17) | Reactiva `observatory.yml`, `watchdog.yml` y `probe-sources.yml` (no `n8n.yml`, que también es programado) y lee el sitio en vivo; si la publicación tiene más de 30 horas, relanza el flujo diario y abre un issue. También lee el `heartbeat.json` de `data-peru` y de `data-n8n`: si un recolector lleva más de 36 h sin latido (o el latido no se puede leer), abre «[datos] … no da señales» (huella `collector-silent-<rama>`), lo recuerda una vez al día y lo cierra cuando el recolector vuelve a latir. Una rama que todavía no existe (404) no se revisa. Si `probe-sources.yml` no terminó bien en `main` en 8 días (GitHub puede saltarse una corrida programada), la relanza en `main`, como mucho una vez al día, sin abrir issue; si la relanzada falla, lo dice en el registro del vigilante. Si otro flujo programado (`n8n.yml`, `drift-audit.yml`, `memoria-cosecha.yml`, `tablero-lento.yml` o `tablero-prospectiva.yml`) falló o no corre en su plazo, abre «[datos] … necesita revisión» (huella `scheduled-<flujo>`) y lo cierra cuando vuelve. Mira también los [precios de combustible](tablero/combustibles.md#si-algo-falla): huella `combustibles`, y las [cuentas de GLP de cada noche](tablero/combustibles.md#si-las-cuentas-de-la-noche-fallan): huella `glp-noche` |
| `tablero-lento.yml` | Cada día (04:34 de Lima) y a mano | Baja el boletín semanal de leptospirosis si hay uno nuevo (5,4 MB, más de 7 minutos) y lo deja en la caché de `tablero.yml`. Falla si la edición nueva no llega o no se entiende: el tablero sigue con la anterior ([externo](tablero/externo.md)) |
| `tablero.yml` | Cuatro turnos por hora (minutos 4, 19, 34 y 49), de los que envía uno, y a mano | Lee las fuentes externas del tablero estratégico, comprueba el contrato y envía el documento a su API; sin el secreto `TABLERO_INGESTA_TOKEN` no envía ([externo](tablero/externo.md)). En cada corrida, aparte, `.github/scripts/pronostico-turno.cjs` compara con el sitio lo que publicó el SENAMHI: la fecha de los pronósticos de 24 horas (lluvia y quebradas) y el número de los avisos meteorológicos y de ríos vigentes. Si falta alguno y no hay una publicación en curso o en espera, lanza `observatory.yml` con el motivo en el título («Falta en el sitio: H2067 M2026-548»). Un naranja o rojo no espera; un amarillo se junta con lo que salga en 3 horas. Hasta 12 veces en 24 horas y 3 por aviso: si después de eso el sitio sigue sin él, abre la incidencia «Un aviso del SENAMHI no entra al sitio», porque ya no es una espera sino un lector que lo pierde |
| `estaciones.yml` | Cada día (20:17 de Lima) y a mano; en un PR que toca `enso/estaciones/` o `data/rios/`, solo sus pruebas | Archiva la lluvia medida y revisa los pluviómetros. Sus avisos están en [Control de estaciones](#control-de-estaciones) |
| `vigilancia-fuentes.yml` | Tras cada corrida de `tablero.yml` en `main`, cada hora (minuto 26) y a mano; en un PR que la toca, solo sus pruebas | Mide durante 14 días fuentes que podrían mejorar el sitio. Cómo leerla, detenerla y quitarla: [vigilancia-fuentes](vigilancia-fuentes.md) |
| `tablero-dengue.yml` | 14:20 y 20:40 de Lima, y a mano | Lee la sala diaria de dengue del CDC, arma las listas de distritos y las guarda en `data-dengue`; el sitio las recoge en su corrida siguiente. Desde el 16 de enero completa el año anterior con el Observatorio del CDC, en unos 13 minutos cada vez que hay una edición más nueva, hasta que una sirva para cerrarlo. Si la sala no responde o su lectura no es creíble, falla y queda la lista anterior ([dengue](tablero/dengue.md)) |
| `glp-senal.yml` | 21:25 de Lima, y a mano; en un PR que toca la señal, solo sus pruebas | Lee la lista de precios de GLP vehicular de OSINERGMIN y guarda cuentas por provincia en `data-glp`. Sale en rojo si no llegó o si la señal quedó escondida; qué hacer, en [glp-senal](tablero/glp-senal.md#si-algo-falla) |
| `tablero-tormentas.yml` y `tablero-tormentas-mac.yml` | En los PR que cambian el cálculo de tormentas, sus herramientas o el programa del radar; el de Linux, también con los contratos del tablero y el contenedor de Google | Solo pruebas, en Linux y en una Mac. El cálculo no corre en GitHub ([tormentas](tormentas.md#el-reloj)) |
| `ci.yml` | En cada PR, también en borrador (un push a una rama sin PR no lo lanza), y a mano (`memoria-cosecha.yml` lo lanza en el PR que abre) | `lint` (compila con Python 3.11, ESLint y complejidad), pruebas sin navegador (`non-browser`) y navegador (`browser`: recorridos y accesibilidad, repartidos en tres equipos) corren en paralelo; el de navegador usa el sitio armado sin red con las respuestas capturadas. `test` queda en verde solo si pasan los tres |
| `revision-ia.yml` | Al abrir, reabrir, subir commits o marcar como listo un PR de los colaboradores de su lista; a mano, con el número de cualquier PR | Claude lee el diff y comenta en el PR, sin aprobarlo ni bloquearlo ([revision-ia](revision-ia.md)) |
| `probe-sources.yml` | Lunes 09:17 UTC, a mano y, en ramas `claude/**`, al cambiar el medidor con «[medir]» en el mensaje del commit | Mide desde GitHub Actions qué URL del registro responden, suma lo que bajaron el recolector del Perú (`data-peru`) y n8n (`data-n8n`) y regenera `registry/sources.json` con los canales de cada URL (en `main`; en otras ramas, en `bot/registry/<rama>`). Antes de escribir, corre con el registro nuevo `build_registry --check`, las pruebas sin navegador y las de `n8n/`: si alguna falla, el registro no llega a `main`, queda en `bot/registry/main`, la corrida termina en rojo y se abre «[datos] El registro medido no pasa las pruebas» (huella `registry-gate`), que se cierra solo con el próximo registro que las pasa. Si `main` cambió mientras se medía, `registry/sources.json` y `n8n/dist` se regeneran sobre lo rebasado con el código de `main`, choquen o no (salen de `reachability.json` y del código; si choca `reachability.json`, se aborta), y las pruebas corren otra vez antes de escribir (`.github/scripts/registry-gate.sh`). Lo que la medición restringe por robots.txt (una URL que pasa a `robots-disallowed`, a `unknown` o con un `hop` nuevo) llega igual a `main`, y solo eso: `tools/registry_restrict.py` toma la `reachability.json` de `main` con las mediciones nuevas de esas URL (y de las que, si no, quedarían menos restringidas que en `main` porque lo de `main` tiene más de 45 días; las demás quedan como en `main`, aunque esta semana su robots.txt no respondiera), porque n8n pide sin leer robots.txt lo que el registro de `main` da por permitido; el issue las lista, y también las que con su medición nueva piden más que en `main` (otro canal, como `peru-server` cuando no respondió el robots.txt del destino de su redirección). Si con el código nuevo de `main` el registro medido no valida, haya chocado el rebase o no, la corrida sigue ese mismo camino. Si GitHub no acepta el push a `main` (la rama está protegida), lo que iba a `main` queda en `bot/registry-pr/main` y un issue trae el enlace para abrir el PR: «[datos] El registro medido espera un pull request» (huella `registry-pr`), que se cierra al fusionarlo. Es una sola rama y lo nuevo reemplaza a lo que esperaba: si una semana el registro no pasa las pruebas y la medición restringe algo, el PR pasa a llevar solo eso, y el issue lo dice. Hasta fusionarlo, la corrida diaria, el recolector del Perú y n8n siguen con el registro anterior, también con las URL que la medición restringe por robots.txt (solo el del Perú vuelve a leerlo antes de pedir): el issue las lista para no dejarlo pasar. La corrida no abre el PR ella misma porque el ajuste que lo permite (*Settings → Actions → General → Allow GitHub Actions to create and approve pull requests*) también le deja aprobarlos. Las mediciones del flujo de validación de n8n (el CSV que baja n8n o el `validacion-actions.json` que deja `n8n.yml`) se suman con `python -m tools.probe_sources --no-probe --import <archivo> --import-vantage n8n-aws` (`n8n-actions-azure` para el de `n8n.yml`) |
| `capture-fixtures.yml` | A mano o al cambiar la herramienta de captura con «[medir]» en el mensaje del commit | Captura las respuestas reales usadas en el backtesting, en la rama `bot/fixtures/<rama>` y como artefacto |
| `probe-feeds.yml` | A mano o al cambiar el sondeo o la lista de feeds candidatos con «[medir]» en el mensaje del commit | Sondea feeds candidatos; informe en `bot/news-probe/<rama>` y como artefacto |
| `scrape-ladder.yml` | A mano o al cambiar la escalera o sus candidatos con «[medir]» en el mensaje del commit | Para fuentes sin API ni feed: prueba `robots.txt`, una petición simple, cabeceras de navegador, Chromium y (si hay clave, y Chromium no tocó rutas que robots.txt prohíbe) Firecrawl, en ese orden, y se detiene en el primer paso que funciona o ante una verificación anti-robots; informe en `bot/scrape-ladder/<rama>` y como artefacto |
| `device-screens.yml` | A mano o al cambiar la herramienta de capturas con «[medir]» en el mensaje del commit | Capturas de Noticias en los dispositivos de referencia, en `bot/screens/<rama>` y como artefacto |
| `n8n.yml` | Lunes 13:17 UTC (08:17 en Lima), a mano y en los PR que cambian `n8n/`, el registro, `fetch.py`, `boletin.py` o el correo de confirmación (un push a una rama sin PR no lo lanza) | Pruebas de los nodos de n8n, armado de `n8n/dist/` y una corrida real del flujo de validación en un n8n en Docker ([n8n](n8n.md)) |
| `memoria-cosecha.yml` | Cada 6 horas (minuto 41), a mano y, como prueba corta sin PR, al cambiar la herramienta en ramas `claude/**` con «[medir]» en el mensaje del commit | Cosecha larga del catálogo histórico ([memoria-desastres](memoria-desastres.md#cosecha-en-github-actions)): baja lo que falte de cada fuente hasta un plazo de 300 min, guarda lo bajado en la caché de Actions y sigue en la corrida siguiente; cuando no falta nada, construye el catálogo sin red y abre un PR desde `bot/memoria-desastres/<inicio>`. Con el PR abierto no baja nada. A mano: «reconstruir» (PR con lo bajado hasta ahora) y «renovar» (cosecha nueva desde cero) |
| `recolector-kit.yml` | Al cambiar el kit, el recolector, `python/enso/` o el registro (en PR y en `main`) | Arma el kit del recolector del Perú, lo instala de verdad en Windows, macOS y Linux y, en `main`, publica el zip en la versión «recolector-kit» ([servidor-peru](servidor-peru.md)) |

Las corridas que publican no se cruzan: la diaria, la que pide el vigilante y
las que piden el recolector del Perú (al subir su copia, entre las 21:00 y las
23:30 de Lima), la consola de documentos (tras cada subida,
[documentos-manuales](documentos-manuales.md)) o n8n (22:50, si se activa su
aviso) comparten el grupo de concurrencia `enso-production-publication` sin
cancelar la que está en curso. Una corrida a mano en otra rama (que no despliega) va a su propio grupo,
`enso-test-<rama>`: en el de producción, al quedar en espera, cancelaría la de `main` que esperaba.
Una copia que llega tarde espera a que termine la publicación y la siguiente
corrida la usa.

**La hora programada no es la hora en que empieza.** GitHub atrasa las corridas
programadas. Entre el 20 y el 28 de diciembre de 2026, la de las 23:37 empezó
entre las 05:21 y las 08:36 de Lima, y la de las 12:17, entre las 15:52 y las
16:58. La edición de la noche salió antes porque el recolector del Perú la pide
al subir su copia (`enso-refresh`, hacia las 21:05). Los turnos de `tablero.yml`
también llegan espaciados: por eso el tablero puede pasar de 3 horas sin datos
nuevos sin que nada haya fallado.

Los flujos de desarrollo nunca escriben en la rama de trabajo: sus commits
dejaban las comprobaciones del PR en «action_required» y llenaban el diff.
Para traer un resultado: `git fetch origin bot/fixtures/<rama> && git
checkout FETCH_HEAD -- python/tests/fixtures/sources` (igual con las otras
ramas `bot/...`), revisar y hacer commit.

Si las pruebas, el pipeline o los recorridos fallan, **no se despliega** y
el sitio sigue mostrando la publicación anterior.

### Que GitHub no apague los flujos programados

GitHub desactiva los flujos programados de un repositorio público tras 60
días sin actividad, y un flujo desactivado no corre ni a mano ni por
`repository_dispatch`. Así le pasó en `main` a la versión
anterior (sin corridas desde el 2026-10-08). Defensas:

- El trabajo `keepalive` del flujo diario reactiva por API `observatory.yml`,
  `watchdog.yml` y `probe-sources.yml` en cada corrida programada; reactivar
  reinicia el plazo. Los demás flujos programados no están en esa lista: si
  GitHub apaga uno, el vigilante lo nota al vencer su plazo (de 2 a 8 días,
  `SCHEDULED` en `.github/scripts/watchdog.cjs`; más de 3 horas sin datos en el
  caso de `tablero.yml`) y abre un issue. Hay que reactivarlo a mano.
- El vigilante (cada 6 horas) reactiva los mismos tres, incluido él mismo.
  Basta con que uno de los dos siga corriendo para que el otro vuelva.
- Fuera de GitHub, el recolector del Perú deja de ver la actualización de
  las 23:37 y el sitio envejece: el vigilante externo (n8n, si está activo)
  revisa `data/manifest.json` y avisa si la publicación tiene más de 30 horas.
- Revisión manual mensual: en *Actions*, ningún flujo debe aparecer como
  *disabled*; si alguno lo está, *Enable workflow* y luego *Run workflow*
  en `observatory.yml`.

## Dengue por distrito

La incidencia «[datos] La lista de dengue por distrito necesita revisión» dice su motivo, y comenta los que aparezcan después.
La cierra sola la siguiente corrida que termina bien y sin motivos.

| Motivo | Qué hacer |
|---|---|
| El corte tiene más de 7 días | Abra la [sala del CDC](https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue). Si tampoco tiene un corte nuevo, espere: el atraso es suyo. Si lo tiene, mire en la última corrida de `tablero-dengue.yml` el código que imprimió |
| En la corrida, `den-sala-caida` | Si dice que falta un control o una tabla, la página cambió: se corrige en `python/enso/tablero/den_sala.py` con una lectura nueva como prueba. Si dice que trae casos en semanas que no pueden ser, o que los cuenta varias veces, la fuente armó mal su tabla o cambió de año a medias: espere al corte siguiente y, si dura una semana, avise al CDC. Si responde 403, 418 o pide una comprobación, no se rodea: se avisa a quien administra el sitio |
| En la corrida, `den-lectura-rechazada` | Si el motivo dice cuántos cortes van, espere: cuando tres distintos repitan las cifras, se aceptan solas. La misma tabla con otra fecha no cuenta como otro corte. En enero puede tomar unos diez días, porque los casos cambian mucho de un corte al siguiente |
| En la corrida, `den-lectura-rechazada` por un corte más viejo o con menos semanas | No se acepta por más que se repita. Compare la sala con la última entrada de `cortes.json` en la rama `data-dengue`. Si la sala retrocedió, o si es enero y el año ya se cerró con el Observatorio, espere. Si el corte guardado es el errado, borre su entrada de `cortes.json`, con todo lo que tiene dentro, y devuelva `casos/AAAA.json` a su versión anterior, o bórrelo si ese corte era el primero del año |
| En la corrida, `den-lectura-rechazada` por una semana sin ningún caso en el país, o con los mismos que la anterior | Si dice que es la última que se usa, no se acepta por más que se repita: es la que más pesa y no se puede estimar. Desde 2018, la semana con menos casos tuvo 21, y ninguna fue igual a la anterior. Queda la lista de antes hasta que la llenen o deje de ser la última, unos diez días a lo más. Si es otra, se acepta con tres cortes que la repitan y se estima con las de los lados. En los dos casos, avise al CDC si dura una semana |
| En la corrida, `den-sala-caida` con «más de dos de las doce últimas semanas no sirven» | Una semana de este año viene sin ningún caso en el país, o igual a la anterior, y con las otras que tampoco sirven o no se pudieron leer ya son más de dos. No se puede estimar tanto: queda la lista de antes. Avise al CDC. Vuelve sola cuando las llenen, o cuando salgan de las doce últimas |
| En la corrida, `den-sin-anio-anterior` | Corra `tablero-dengue.yml` a mano: baja el año anterior del Observatorio y arma la lista. Si el registro dice `den-cierre-caido` y que faltan libros, el Observatorio no respondió: reintente más tarde. Si dice que los libros no tienen la forma esperada, o en otra corrida que el Observatorio no es más nuevo que lo ya visto, reintentar no sirve: siga la fila de `den-anio-sin-cerrar` |
| La corrida falló en «pruebas» o en «publicar» | No es la fuente. Abra la corrida de `tablero-dengue.yml` y mire el paso en rojo: una prueba que falla con `main`, una instalación o una subida a `data-dengue` que no pudo |
| El sitio muestra una lista vieja o ninguna | En la última corrida de `observatory.yml`, mire el paso «Fetch the dengue lists» (`den-sin-copia`) |
| Aviso `den-salto` o `den-borrado` | Compare el distrito, o el departamento, con la [sala del CDC](https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue) y con el corte anterior, en la historia de `casos/` de la rama `data-dengue`. Si el cambio es de verdad, no hay nada que hacer: el aviso se va en una o dos semanas. Si es un error, avise al CDC |
| Aviso `den-borrado` de un departamento o una provincia | Abra la sala y elija ese departamento. Si no sale, o sus casos son muchos menos que hace unos días, la fuente lo perdió: avise al CDC, y diga a quien use la lista que ese lugar no está. **En las primeras semanas de enero** la sala empieza de cero y esa comparación no vale: si no trae ningún caso, haga lo mismo; si trae algunos, puede ser que solo tarde en notificar, y conviene esperar la lectura de la semana siguiente. Si para entonces el aviso sigue, avise al CDC. Saldrá alguno sin que le falte nada: con la historia desde 2019, de ninguno a cuatro lugares cada enero, y quizá más en la primera lectura. El aviso sale hasta que vuelva la mitad de los casos que traía en esas semanas, 84 días a lo más. Si pasan en las primeras semanas de enero y el año cerrado sí tiene sus casos, sale otra vez con fecha nueva, aunque ya se hubiera anotado: anótelo con esa fecha. En las primeras semanas del año, el aviso compara con lo que se esperaba por diciembre y por los demás departamentos: un lugar puede traer lo mismo que en diciembre y salir, porque en los demás hay muchos más. Si de verdad ya no tiene, anote su código y **la fecha que da el aviso** («desde el corte del…»), no la de hoy, en `comprobados.json`, en la raíz de la rama `data-dengue`; si no existe, créelo: `{"20": "2027-01-14"}`, o `{"20": "2027-01-14", "2401": "2027-01-15"}` si son dos. El código es el del **ubigeo del INEI**, no el del RENIEC, que numera distinto: Piura es 20, Puno 21 y Tumbes 24. Un departamento son los dos primeros dígitos y cubre a sus provincias; una provincia, los cuatro. Antes de guardar, mire en Actions que `tablero-dengue.yml` no esté corriendo: si la rama cambia mientras corre, esa corrida no puede guardar. El aviso se va en la corrida siguiente. En su registro, `den-comprobado` dice a qué lugar corresponde cada marca y si calla algo, o qué fecha le tocaba, y `den-comprobados-ilegible`, qué está mal escrito. Si el lugar vuelve y se pierde otra vez, el aviso sale de nuevo |
| Aviso `den-corte-repetido` | La sala cambia la fecha todos los días y no los casos: dejó de actualizarse. A los siete días abre la incidencia. Avise al CDC; no hay nada que corregir aquí |
| Aviso `den-pais-salta` | Abra la [sala del CDC](https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue) y compare las dos semanas que dice con la sala semanal o con las noticias del MINSA. Si la fuente suma casos de semanas anteriores o le falta una parte del país, avise al CDC y no use el orden de la lista. En enero puede ser solo el atraso de los feriados: si en los cortes siguientes a esas semanas les siguen llegando casos, espere. Si el salto es de verdad, no hay nada que hacer: el aviso se va en cuatro semanas |
| Aviso `den-proyeccion-fuera` | La proyección de casos del país falló su rango más de lo previsto. No la use para planificar. Rehaga la prueba con la temporada en curso ([cómo](tablero/dengue.md#reajustar-el-modelo)); si la regla ya no pasa, el archivo sale con `publica: false` y el sitio dice que no hay proyección |
| Aviso `den-proyeccion-vieja` | La prueba tiene más de 400 días. Rehágala junto con el modelo ([cómo](tablero/dengue.md#reajustar-el-modelo)) |
| Aviso `den-sin-proyeccion` | Dice qué falta. Si a la sala le falta una semana cerrada, mire en la [sala del CDC](https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue) si también falta ahí: si es así, espere el corte siguiente. Si faltan los casos de un lugar, siga lo que dice `den-borrado`. La lista de distritos sale igual |
| Aviso `den-doble` | Abra la sala, elija ese departamento, o el de esa provincia, y sume a mano dos o tres distritos con otra fuente: el boletín de la región o la sala semanal. Si está contado dos veces, sus distritos salen más arriba de lo que les toca: avise al CDC y no use su lugar en la lista. El aviso se va cuando la fuente lo corrija |
| Aviso `den-cambio-grande` | El CDC rehízo sus cifras y ya se usan. Mire si el cambio tiene sentido; el aviso dura siete días |
| Aviso `den-anio-sin-cerrar` | Hágalo pronto: las listas de diciembre no se pueden comprobar hasta que se complete el año, y se pierden 90 días después de su periodo. En una computadora, desde `python/`, instale `requirements-dengue.txt`, corra `python -m tools.dengue_fuentes cierre --archivo <copia de data-dengue>` y suba el resultado a la rama. Si el Observatorio cambió de forma, se corrige en `python/tools/dengue_fuentes.py`; después, borre `cierre-rechazado.json` de la copia, o el programa no volverá a pedir la misma edición. En la nota dice por qué se rechazó. Si dice que no cuadra con lo guardado (otro total, otros distritos, un departamento que falta) y al comparar a mano el que está mal es el archivo, borre también `casos/AAAA.json` de la copia y corra otra vez el mismo comando: sin nada con qué compararlo, el Observatorio entra tal como viene |
| Aviso `den-sin-codigo` | Agregue el nombre a `OTROS_NOMBRES` de `den_sala.py` o, si el distrito es nuevo, a `RECIEN_CREADOS` de `den_modelo.py` |
| Aviso `den-peor-que-el-mapa` o `den-fuera-de-rango` | La página ya lo dice. Reajuste el modelo ([cómo](tablero/dengue.md#reajustar-el-modelo)); si tampoco gana, quite la línea del tablero |
| Aviso `den-modelo-viejo` | Reajuste el modelo |

Los demás códigos salen como avisos en la página y en la corrida; su tabla está en [dengue](tablero/dengue.md#cuando-algo-falla).

## Tormentas

Las calcula Google Cloud, con una Mac de respaldo; no GitHub. `tablero.yml` y `watchdog.yml` abren y cierran cuatro incidencias:

| Incidencia | Cuándo se abre |
|---|---|
| «No se calculan las tormentas» | Pasan más de 24 horas sin un cálculo. Antes no: de noche es normal que la Mac duerma |
| «A las tormentas les falta un modelo del tiempo» | El último cálculo se hizo sin GFS o sin IFS |
| «No se comprueban los pronósticos de tormentas» | La cuenta de aciertos lleva más de 3 días de atraso o todavía no empieza: el primer día de uso es normal |
| «Las tormentas aciertan menos que lo habitual» | En los días comprobados, decir lo habitual a esa hora acertó más, y todo el intervalo del 90 % lo confirma |

Ninguna se abre antes del primer cálculo. Qué hacer con cada una: [tormentas](tormentas.md#el-reloj). La variable `TORMENTAS`
con `no` las cierra, pero no detiene el cálculo: eso se hace en la Mac, con `tormentas_equipo.py --quitar`,
y en Google, desde Cloud Shell, con `nube/tormentas/instala.sh --quitar`.

## Registro de incidencias

Cada corrida escribe `run-report.json` con todas las incidencias:
severidad (`info`, `warning`, `error`, `critical`), fuente, etapa
(`fetch`, `parse`, `validate`, `derive`, `publish`), código y huella.
El flujo `despues-de-publicar.yml` las convierte en issues con la etiqueta
`incidente-datos`:

- Una incidencia nueva abre un issue con el mensaje, la corrida y la
  fecha en que apareció.
- Si se repite, se actualiza el mismo issue (contador y última corrida)
  en lugar de abrir otro.
- Cuando deja de aparecer, el issue se cierra con un comentario. La
  excepción es `format-drift`: que la huella vuelva a ser estable no dice
  que los valores estén bien, así que su issue recibe un solo comentario
  («ya no se detectó») y lo cierra una persona después de revisar los
  valores. Si el cambio vuelve a aparecer con el issue abierto, se agrega
  un comentario «volvió a detectarse» (editar el cuerpo no le avisa a nadie)
  y sale en el correo como incidencia que se repite.
- **Reconocer una incidencia revisada**: cierre su issue como «no planeado»
  (*Close as not planned*). Mientras el detalle sea el mismo (el cuerpo
  guarda su huella, `enso-msg`), la corrida no abre otro issue: solo anota
  el contador en el cerrado, sin avisar a nadie. Si el detalle cambia
  (otros valores, otros avisos afectados), reabre ese mismo issue con un
  comentario que muestra lo nuevo. Cerrar como «completado» no reconoce
  nada: si vuelve, se abre un issue nuevo. Útil para avisos conocidos y
  explicados, como la errata del ICEN de septiembre en el informe del ENFEN
  (#116), que de otro modo sigue abierto cada día.
- Solo las corridas de `main` sincronizan issues, abren «La actualización
  diaria falló», mandan el correo y despliegan. Una corrida de
  `observatory.yml` lanzada en otra rama (a mano o por `enso-refresh` con
  otra referencia) solo imprime el plan de `python -m tools.sync_issues
  --dry-run` y no toca el sitio.
- Una corrida que falla abre «La actualización diaria falló», que se
  cierra sola con la siguiente corrida buena. Vale para todas las corridas
  de `observatory.yml`, también la que se lanza al fusionar en `main`. También si un job pasó su
  límite de tiempo (GitHub lo marca «cancelled»): el pipeline tiene 26 min
  y el build 50. También si solo falló el job
  `archive`: el sitio se actualizó, pero `data-archive` y su copia del
  histórico de noticias no. El despliegue no espera al archivo a propósito:
  los datos y avisos oficiales salen aunque `data-archive` falle; a cambio,
  si en la corrida siguiente el sitio tampoco responde, el histórico se
  rehace con una copia a la que le faltan las notas de esa corrida.

### Qué puede frenar una publicación

Los avisos nuevos salen salvo que el pipeline encuentre un error crítico en los datos o falle una de estas pruebas (marca
`nucleo`). La pregunta para poner una aquí es una sola: si falla, ¿es mejor que la gente siga viendo los avisos de la
edición anterior? Si no lo es, la prueba no lleva la marca: corre en el PR y otra vez después de publicar.

| Prueba | Qué evita que salga |
|---|---|
| `test_nucleo.py::test_las_paginas_de_los_avisos_abren_y_son_de_esta_edicion` | Resumen, Noticias, Boletín o Mi zona que no abren, en las versiones A y B |
| `test_nucleo.py::test_el_mapa_dice_el_nivel_de_cada_departamento` | Un mapa con un nivel que no es el de los avisos, en cualquiera de sus cuatro versiones |
| `test_nucleo.py::test_el_mapa_pinta_el_nivel_con_el_color_de_la_leyenda` | Un mapa que no se ve, o con un color que no es el del nivel |
| `test_nucleo.py::test_el_boletin_no_dice_ni_mas_ni_menos_que_los_avisos` | Un Boletín que calla un rojo o lo inventa |
| `test_nucleo.py::test_lo_que_se_manda_cuenta_los_departamentos_en_rojo` | Un correo o un texto de WhatsApp con otra cuenta de departamentos en rojo |
| `test_nucleo.py::test_la_portada_nombra_cada_departamento_en_rojo_y_ninguno_mas` | Una portada sin un departamento en rojo, o con uno que no lo está |
| `test_nucleo.py::test_mi_zona_dice_el_nivel_del_distrito` | Un distrito con el nivel de otro lugar o del aviso entero, o un aviso que no dice quién lo dio ni hasta cuándo |
| `test_geo_console.py::test_api_with_node` | Correcciones de lugares y avisos sin permiso |
| `test_doc_uploads.py::test_upload_api_with_node` | Subir documentos sin permiso |
| `test_doc_uploads.py::test_documents_page_is_private_and_reuses_the_console_session` | La consola de documentos abierta a cualquiera |
| `test_tablero_consola.py::test_api_con_node` | Leer o escribir en el Tablero sin cuenta o con el rol de otro |
| `test_tablero_consola.py::test_las_contrasenas_no_se_escriben_en_el_repositorio` | Contraseñas en el repositorio, que es público |
| `test_boletin.py::test_subscription_api_with_node` | Ver o cambiar la suscripción de otra persona |
| `test_uso.py::test_usage_api_with_node` | Guardar datos que identifiquen a quien visita el sitio |
| `test_alert_map.py::test_ab_api_with_node` | Que otra página envíe datos a la comparación de versiones |
| `test_browser.py::test_no_inline_scripts_and_strict_csp` | Un sitio que deja correr código puesto en un titular |
| `test_boletin.py::test_email_escapes_hostile_text` | Un correo que lleva código de un titular |
| `test_boletin.py::test_links_from_sources_are_http_only_and_dates_are_iso` | Un enlace de una fuente que ejecuta código |
| `test_boletin.py::test_csv_cells_never_start_a_formula` | Un archivo CSV que ejecuta una fórmula al abrirlo |
| `test_news.py::test_history_is_append_only_and_csv_is_safe` | Lo mismo en el CSV del histórico de noticias |
| `test_boletin.py::test_the_share_page_escapes_hostile_text` | Una vista previa del Boletín que lleva código de un titular |
| `test_archive.py::test_news_day_page_escapes_feed_text` | Una página del archivo de noticias que lleva código de un titular |
| `test_reports.py::test_llm_error_never_publishes_the_secret_webhook_url` | Una dirección secreta en el informe de la corrida, que es público |
| `test_datos_internos.py::test_no_hay_datos_internos_en_los_archivos_que_sigue_git` | Datos internos de una institución |
| `test_prepare_site.py::test_rewrites_address_and_hides_repo` | Direcciones equivocadas en el sitio publicado |
| `test_prepare_site.py::test_private_pages_are_not_indexed_cached_or_framed` | Las páginas privadas en los buscadores o dentro de otra página |
| `test_prepare_site.py::test_code_leak_fails` | Un sitio publicado que enlaza lo que no debe |

Los niveles se comparan con una cuenta aparte (`python/tests/nucleo_cuenta.py`), que sale del archivo de avisos y de la hora,
sin usar el código del sitio. Se miran a la hora de la edición y ocho horas después: la de la noche se lee casi toda al día
siguiente, y los niveles del SENAMHI cambian a medianoche. En un aviso de quebradas, el distrito que no está en su lista
queda fuera solo si la lista está entera (suma las quebradas del título); si no, vale el nivel de todo el departamento. Si esa cuenta y el sitio no coinciden, no se publica y se abre «La actualización diaria falló».

**Una prueba falla después de publicar.** El sitio ya está al día; el issue «[pruebas] El sitio se actualizó, pero hay pruebas
que fallan» trae la lista y se cierra solo cuando pasan todas. Baje los artefactos `pruebas-tras-publicar-…` de la corrida y
decida (este issue no se manda a `ALERT_EMAILS`: GitHub avisa por correo a quien sigue el repositorio): si el sitio está mal, corríjalo, o revierta el PR que lo cambió (la reversión se publica sola al fusionarse); si está
mal la prueba, corrija la prueba. Una falla que puede engañar a alguien sobre un aviso se atiende el mismo día.

### Avisos por correo a otras direcciones

GitHub ya avisa por correo de cada issue a quien sigue el repositorio. Para
que el aviso llegue también a otras direcciones (sin cuenta de GitHub), la
actualización diaria y el vigilante mandan un correo propio al terminar:

- **Una vez por corrida y solo si algo cambió:** incidencias nuevas (con
  su detalle y enlace), las que se repiten («La actualización diaria
  falló», «El sitio publicado está desactualizado», el recordatorio diario
  de un recolector que no da señales y un `format-drift` que volvió a
  detectarse) y las resueltas. Una incidencia que sigue igual que el día
  anterior no vuelve a mandar correo.
- **A quién:** el secreto del repositorio `ALERT_EMAILS` (Settings →
  Secrets and variables → Actions → Secrets), con las direcciones
  separadas por comas. Se cambia ahí, sin tocar el código; vacío o sin
  definir, no se envía nada. Van en copia oculta. Antes era una variable:
  todavía se lee si no hay secreto, pero conviene pasarla y borrarla.
- **Por dónde sale:** cualquier servidor SMTP (el de la institución, Gmail
  con contraseña de aplicación, SendGrid, Resend…), con los secretos
  `SMTP_HOST`, `SMTP_PORT` (465 o 587), `SMTP_USERNAME` y `SMTP_PASSWORD`.
  El remitente es la variable `ALERT_FROM` o, sin ella, `SMTP_USERNAME`.
- Si `ALERT_EMAILS` tiene direcciones pero falta `SMTP_HOST`, o el envío
  falla, la corrida lo anota como advertencia y no se detiene.

Para probarlo sin enviar: `python -m tools.alert_email --since
2026-10-22T00:00:00Z --dry-run` (desde `python/`, con `GITHUB_TOKEN`,
`GITHUB_REPOSITORY` y `ALERT_EMAILS`) muestra el correo que saldría.

Códigos de aviso y error. `python/tests/test_docs_codes.py` exige que cada
código que registra el pipeline esté en esta tabla. `archive-channel`,
`carried-forward` y `probe-found` son esperados y no abren issue (`IGNORE` en
`python/tools/sync_issues.py`):

| Código | Significado | Qué hacer |
|---|---|---|
| `unreachable` | La fuente no respondió por ningún canal. El mensaje termina con la causa y a quién le toca | Hacer lo que dice esa última frase ([cuando una fuente no responde](#cuando-una-fuente-no-responde)). Una falla de su servidor suele ser temporal |
| `archive-channel` | Se usó la copia del Internet Archive | Nada, salvo que sea permanente |
| `relay-stale` | La última copia del recolector desde el Perú y su último latido tienen más de 36 h: el equipo no está corriendo | Pedir en el equipo del recolector que ejecuten VERIFICAR y envíen el informe ([servidor-peru](servidor-peru.md#si-algo-falla)) |
| `relay-sources-down` | El recolector sigue subiendo su latido, pero hace más de 36 h que ninguna fuente peruana le responde | Nada en el equipo: son las instituciones. `heartbeat.json` en `data-peru` dice qué respondió cada una |
| `relay-missing` | La rama `data-peru` no existe, o existe pero su `index.json` no se pudo leer. Dice cuántas URL del registro solo responden desde el Perú | Instalar el recolector ([servidor-peru](servidor-peru.md)) o revisar su última subida |
| `relay-goal-missed` | La copia del Perú de esa noche no trae el PDF del comunicado o de los informes técnicos más recientes, que el recolector debía guardar. Junto a cada documento va lo que anotó el recolector de su último intento (clase, estado HTTP, motivo y servidor) | Pedir en el equipo del recolector que ejecuten VERIFICAR y envíen el informe ([servidor-peru](servidor-peru.md#si-algo-falla)); si el documento hace falta antes, subirlo en la consola de documentos |
| `relay-sinadef-missing` | El recolector del Perú sube su copia, pero hace más de 36 horas que no cuenta las muertes del SINADEF, o nunca las contó. Dice qué anotó de su último intento. Mientras tanto el tablero sigue con la cuenta anterior y su fecha, y después dice que no hay | Leer el motivo. «Ya no trae la columna…» u otro cambio del archivo: corregir `python/enso/sinadef.py`, publicar el kit y ejecutar `otras-acciones/ACTUALIZAR` en el equipo. HTTP 403 o una verificación antirobots: el Minsa dejó de permitirlo, no se rodea y se le pide acceso |
| `relay-desvios-missing` | El recolector del Perú sube su copia, pero hace más de 36 horas que no lee el desvío que Provías escribe para cada vía cortada, o solo lo lee a medias. Dice el motivo. Ninguna página lo muestra: el sitio no cambia | Leer el motivo. «Ya no trae el campo…» u otro cambio de forma: corregir `python/enso/desvios_escritos.py`, publicar el kit y ejecutar `otras-acciones/ACTUALIZAR` en el equipo. HTTP 403 o una verificación antirobots: Provías dejó de permitirlo y no se rodea; se apaga desde el registro ([servidor-peru](servidor-peru.md)). «Hay … cierres y se leen 80 por noche»: nada, se leen por turnos |
| `relay-n8n-missing` | La rama `data-n8n` no existe o no se pudo leer: no hay segundo canal si Actions no alcanza una fuente | Revisar el flujo «ENSO · Recolector n8n» ([n8n](n8n.md)) |
| `relay-n8n-stale` | La última corrida de n8n tiene más de 36 h | Revisar que el flujo siga activo en n8n |
| `n8n-flow-old` | El recolector o el boletín corren en n8n con una versión distinta de la del repositorio: lo que se arregló después no está en marcha. De los otros cinco flujos (validación, vigilante, reloj del Tablero, extractor y correo de confirmación) no se sabe qué versión corre | En n8n, abrir el flujo que ya existe, borrar sus nodos y ahí importar el archivo que dice el mensaje ([n8n](n8n.md#cambios-y-actualizaciones)). Sin borrarlos quedan los viejos y los nuevos, y el boletín puede salir dos veces. Si es el del boletín, siga ahí el orden: primero se publica el sitio |
| `n8n-bulletin-quiet` | El flujo del boletín lee la lista de suscripciones cada hora, también con `send` en `false`, y lleva más de un día sin leerla: nadie de la lista recibe avisos | En n8n, ver si el flujo está activo, si `use_list` está en `true` y qué dice su última ejecución ([n8n](n8n.md#cambios-y-actualizaciones)). Si se desactivó a propósito, volver a activarlo |
| `relay-n8n-sources-down` | n8n corrió hoy, pero ninguna fuente le respondió | Nada en n8n: son las fuentes o la red de su nube; se usan copias de hasta 72 h |
| `news-history-missing` | La publicación anterior no trajo el histórico de noticias tras tres intentos (el mensaje dice si no existe o si el sitio no respondió). Advertencia si se rehízo con la copia de `data-archive` (`sources/news/items.jsonl.gz`); error si tampoco se pudo leer la copia: se publican solo las notas de hoy y el histórico queda marcado `restarted`. El error se repite en cada corrida hasta que se lea la copia (la copia no pierde notas: el job `archive` solo le agrega) | Revisar el sitio publicado y el paso «News history backup» de la corrida |
| `news-history-restored` | Esta corrida le agregó al histórico publicado notas de la copia de `data-archive` que no tenía (una corrida anterior no llegó a desplegar o lo publicó incompleto), o aceptó como está un histórico `restarted` porque `data-archive` no tiene copia | Ninguna: se resolvió sola |
| `withdrawn-notes-unreadable` | `config/noticias-retiradas.json` tiene notas y el secreto `RETIRADAS_CLAVE` falta, es de otra lista, o el archivo está dañado: no se sabe cuáles son. La corrida publica los avisos oficiales y deja fuera todas las notas de prensa; el histórico no se pierde (está entero en `data-archive`) | Volver a poner el secreto, desde el gestor de contraseñas. Si se perdió, rehacer la lista con el registro privado ([Retirar una nota](#retirar-una-nota-a-pedido-de-una-persona)) |
| `news-reader-restored` | Informativa: notas de feeds que se leen una vez al día que vienen de su última lectura (guardada en la caché de Actions), porque la corrida que las leyó no llegó a publicar | Ninguna |
| `feeds-reader-unknown` | Los feeds que se leen una vez al día no se pidieron: no había estado guardado (la caché de Actions no se leyó) y la publicación anterior no bastaba (el sitio no respondió, o una corrida que no llegó a publicar pudo haberlos pedido), así que no se sabía cuándo se pidieron por última vez. Esa corrida cuenta como su pedido: se vuelven a pedir 20 h después | Ninguna si es aislada; si se repite, revisar el sitio y el paso «Restore the reader-feed state» |
| `site-file-large` | Un archivo de la publicación pesa 20 MiB o más (el mensaje dice cuál); Cloudflare Pages no sirve archivos de más de 25 MiB y uno así hace fallar el despliegue entero | Si es una parte de `news/partes/`, bajar `partes.BUDGET`; si es otro archivo, publicarlo en partes (`python/enso/partes.py`, `SEGMENTED`) antes de que llegue a 25 MiB |
| `site-file-too-large` | Error: un archivo de la publicación pasa de 25 MiB. `validate_publication` detiene la publicación (el sitio sigue con la anterior) en vez de dejar que falle el despliegue sin decir por qué | Lo mismo que `site-file-large`, ya |
| `relay-token-expiring` | El token de GitHub de un recolector vence en menos de 21 días: el del Perú (fuente `relay-peru`) o la credencial de n8n (`relay-n8n`). Ambos anotan su vencimiento en `collector.token_expires_at` | Perú: crear un token nuevo y ejecutar INSTALAR en el equipo con ese token ([servidor-peru](servidor-peru.md#1-token-de-github)). n8n: crear otro token y actualizar la credencial «GitHub ENSO (n8n)» ([n8n](n8n.md), pasos 2 y 3) |
| `relay-kit-outdated` | El kit del recolector del Perú es anterior a lo que el sitio necesita (su `contract` es menor que `MIN_COLLECTOR_CONTRACT`): sigue subiendo copias, pero sin lo nuevo | Ejecutar `otras-acciones/ACTUALIZAR` en el equipo del recolector ([servidor-peru](servidor-peru.md#mantenimiento)) |
| `senamhi-avisos-unread` | La copia del Perú no trae la tabla de avisos del SENAMHI (`?p=aviso-meteorologico`) o no tiene filas legibles. Desde el 17-12-2026 esa página es la aplicación `observatorio.senamhi.gob.pe` y no trae filas en el HTML, así que esa página ya no se espera que se lea: la lista llega del servicio de la aplicación. Si tampoco se lee ese, el nivel de los avisos de Telegram y del COEN sale del GeoServer del SENAMHI, pero **los avisos que ninguno de los dos difunde no se ven en el sitio** (así faltó el rojo 537 el 25-12-2026). El mensaje dice por qué no sirvió la copia del servicio (`servicios.senamhi.gob.pe/api/risks/weather-warnings`, confirmada desde el Perú el 24-12-2026); si responde 404, el SENAMHI cambió la ruta: `scripts/senamhi/descubrir_api.py`, corrido en el equipo del Perú, la busca en el código de la aplicación | Si `idesep-unread` también está abierto, el mapa queda gris: atender ese primero. Si la página vuelve a traer filas: ver esa URL en `logs/recolector.log` del equipo; si respondió y no se lee, ajustar `python/enso/senamhi_avisos.py` |
| `senamhi-avisos-stale` | La tabla de avisos del SENAMHI (respaldo del nivel, ver `senamhi-avisos-unread`) tiene más de 36 h (la última noche no se pudo bajar) | Normalmente es temporal; mientras dure, no se ve un aviso nuevo que ni Telegram ni el COEN difundan |
| `senamhi-api-unread` | Con la clave en el secreto `SENAMHI_API_KEY`, la API de interoperabilidad del SENAMHI (`interoperabilidad.senamhi.gob.pe/api`, `/weather-warnings/active` y `/issued`; `python/enso/senamhi_api.py`) no respondió, respondió otro código (401: falta la clave o no existe; 403: la IP de origen no está registrada en la cuenta o la cuenta no tiene el grupo de avisos; 429: límite de consultas) o su respuesta no tiene el sobre `{status, data}`. El nivel de los avisos sale entonces de la copia del Perú de la página y del GeoServer, como sin clave | Probar la clave: `curl -s -H "apikey: …" https://interoperabilidad.senamhi.gob.pe/api/weather-warnings/active`. La clave solo vale desde las IP registradas en la cuenta (las de GitHub Actions cambian en cada corrida): no ponerla en GitHub, sino en el equipo del recolector ([cómo](servidor-peru.md#clave-de-la-api-del-senamhi-opcional)). Si responde 401, pedir una nueva al SENAMHI y cambiar el secreto; si cambió la forma, ajustar `senamhi_api.py` con la guía de la API (`/management/catalog`) |
| `senamhi-avisos-partial` | La tabla de avisos del SENAMHI se leyó, pero algunas filas no: una etiqueta de nivel que no está en la escala conocida (AMARILLO, NARANJA, ROJO; «NIVEL 1» es «sin aviso») o filas con campos ilegibles; o llegó sin ningún aviso. Esos avisos quedan «sin nivel» sin que la tabla entera falle y, si nadie más los difunde, solo siguen en el sitio los que ya estaban en la publicación anterior, hasta que terminen. La lista figura «(incompleta)» o «(vacía)» entre las fuentes que no respondieron | Comparar la escala de la página (`AVMET_NIVELES` en la forma de noviembre de 2026, la columna «Nivel» en la anterior) con `LEVEL_NAME` y `NO_WARNING` de `python/enso/senamhi_avisos.py`; ver `docs/niveles-de-aviso.md` |
| `alert-level-unread` | Un aviso de una fuente que sí asigna niveles (capas del SENAMHI, CENVUL, PTWC, boletines de tsunami de la DHN) llegó sin nivel leído, o un aviso que cita su número sigue sin nivel 48 h después (PDF del COEN o tabla del SENAMHI) | El campo o el vocabulario del nivel cambió: comparar la respuesta archivada con `enso/severity.py` (`SCALES`, `_SEVERITY_BY_FEED`) y seguir [niveles-de-aviso.md](niveles-de-aviso.md). En el mapa el aviso figura «Nivel no leído», nunca como verde |
| `alert-level-norule` | Una fuente de peligros nueva no tiene regla de niveles en `severity.level_status` | Decidir si la institución asigna niveles (y leerlos) o por qué no (`no-aplica`, `sin-escala`…) y agregar la regla con su prueba |
| `alert-level-conflict` | El PDF del COEN y la capa del SENAMHI dan otro umbral al mismo aviso hidrológico | El mapa usa el del PDF y la ficha marca «≠» con el otro; revisar cuál es el vigente (el aviso pudo actualizarse entre una y otra) |
| `alert-map-grey` | La mitad o más de los avisos de pronóstico vigentes o próximos (al menos 4) no tienen nivel ni zonas: quien abre el sitio ve el mapa de alertas gris. El mensaje da cuántos y por qué razón (pendiente, varios niveles…) | Revisar las incidencias abiertas de las fuentes de niveles (GeoServer del SENAMHI, GEOSINPAD, tabla de avisos del SENAMHI, PDF del COEN) y [niveles-de-aviso](niveles-de-aviso.md) |
| `idesep-unread` | Avisos meteorológicos del SENAMHI que citan su número sin mapas legibles en el GeoServer del SENAMHI (no respondió: en esa corrida no se le pide más; respondió datos ilegibles: solo ese aviso queda sin nivel; sus mapas no empiezan el día de la vigencia del aviso, o no se conoce esa vigencia porque no se leyó el PDF del COEN: `coen-documents-failed`): quedan «Nivel pendiente» | Probar la capa `g_aviso:view_aviso` con `viewparams=qry:<número>_1_<año>`; si cambió, ajustar `python/enso/senamhi_idesep.py` |
| `aviso-from-maps` | Informativo: avisos del SENAMHI leídos de sus mapas porque la lista copiada anoche aún no los trae (`avisos_mapas.py`), con su número y su nivel | Nada: la entrada de la lista la reemplaza. Si el mismo número sigue así más de un día, ver por qué la lista no se actualiza (`senamhi-avisos-stale`, `senamhi-avisos-unread`) |
| `idesep-replaced-unseen` | El SENAMHI reemplazó uno o más días de un aviso por los de otro, y ese otro no se ve en el sitio o su dibujo no se leyó. Los días reemplazados siguen pintados: puede haber un nivel de más, y ningún aviso falta (`avisos_cerrados.py`) | Se resuelve solo cuando el aviso nuevo se lee. Si sigue más de un día, buscar en la página del SENAMHI qué aviso lo reemplazó y ver por qué no está (`idesep-unread`, `aviso-from-maps-failed`) o si ahora cubre menos de la mitad de los mismos distritos (`avisos_cerrados.SHARE`) |
| `aviso-from-maps-failed` | La búsqueda de avisos nuevos en los mapas falló. Los de la lista salen como siempre; uno emitido después de la copia nocturna no se ve salvo que lo difundan Telegram o el COEN | Leer el error en el mensaje y revisar `enso/avisos_mapas.py`; comparar a mano con la página de avisos del SENAMHI |
| `drawn-zones` | El dibujo de un aviso del SENAMHI (precipitaciones de 24 horas, peligro de incendios) no se pudo leer. Ese aviso se publica en todo departamento que nombra, como antes de tener zonas, y los demás conservan las suyas | Mirar en `data/feed.json` el `detail.shapes` del aviso que nombra el mensaje y corregir el lector (`drawn_zones` o `short_term`, `enso/senamhi_idesep.py`). No falta ningún aviso: solo es menos preciso |
| `idesep-level-vocab` | Los mapas de avisos del SENAMHI traen un nivel fuera de «Nivel 1» a «Nivel 4»: esas zonas no se pintan | Ver el valor en el mensaje y agregarlo a la lectura de `senamhi_idesep._rank` si es un nivel nuevo |
| `alert-level-approx` | El nivel de un aviso se leyó por aproximación: la palabra de la fuente está a una letra de una de la escala («amarrillo», «naraja») y no hay otra igual de cerca | El mapa lo muestra con su nivel y la ficha dice «lectura aproximada de …». Confirmar en la respuesta archivada; si la fuente adoptó esa grafía, agregarla al vocabulario de `enso/severity.py` con su prueba ([niveles-de-aviso.md](niveles-de-aviso.md)) |
| `manual-download-needed` | Uno o más documentos (comunicado o informe técnico del ENFEN, boletín semanal del IMARPE) no llegaron por ninguna ruta automática y quedaron pendientes en `data/manual-needed.json`. El mensaje dice cuáles y qué URL abrir | Abrir cada URL en un navegador (pasar la verificación si aparece), guardar el PDF y subirlo en `/admin/documentos.html` ([documentos-manuales](documentos-manuales.md)); la actualización que se inicia al subirlo lo lee y lo valida. Es un solo issue para todos: se cierra solo cuando ya no falta ninguno |
| `manual-unreadable` | La rama `data-manual` tiene un `index.json` que no se pudo leer: los PDF subidos a mano no se usan en esta corrida | Revisar el último commit de la consola de documentos en `data-manual` ([documentos-manuales](documentos-manuales.md)) |
| `carried-forward` | Se conservó el dato de la publicación anterior | Revisar la fuente si persiste |
| `format-drift` | Cambió la huella del formato de la misma URL pero se pudo leer. Su issue no se cierra solo (ver arriba) | Revisar que los valores sigan siendo correctos, actualizar las pruebas y cerrar el issue |
| `history-rewritten` | La fuente respondió con la forma de siempre, pero más del 2 % de sus valores antiguos (anteriores a los últimos 24 periodos) cambió más de 0,25 respecto de la publicación anterior (`python/enso/drift.py`). Lo provoca una columna corrida, otra base climática u otra variable, o una reprocesamiento de la institución (PSL reescribió así la serie Niño 3.4 ERSSTv6 entre el 6 y el 18 de noviembre de 2026). Como `format-drift`, su issue no se cierra solo | Comparar en `data-archive` (`sources/<id>/`) la copia de ayer con la de hoy; si es un reprocesamiento oficial, anotarlo y cerrar el issue; si es el lector, corregirlo con la copia como prueba |
| `series-shrunk`, `series-regressed`, `series-missing` | Una serie de la fuente perdió puntos (respuesta recortada o un bloque que el lector dejó de leer), su último dato es anterior al publicado (espejo, caché o copia atrasada de un recolector) o una región que estaba ya no aparece (`python/enso/drift.py`). Como comparan con la publicación anterior, solo aparecen el día del cambio: sus issues no se cierran solos | Abrir la URL de la fuente y la copia en `data-archive`; si la fuente está bien, el lector perdió una parte: agregar la copia a `python/tests/fixtures/` y corregirlo |
| `relay-carried-copy` | Una fuente de datos (índices ENSO, CPC, PSL, IGP, ENFEN…) se leyó de una copia que n8n o el recolector del Perú conservan de una corrida anterior (`carried` en el `index.json` de `data-n8n` o `data-peru`, hasta 72 h desde su descarga): el servidor falló desde Actions y también en el último intento del recolector, o la copia ya tiene más días que la cadencia de la fuente. El dato publicado es el de esa copia (se ve `relayCarried`, `copyAt` y `upstreamDown` en `sources.json`, `sources/<id>.json` y `freshness.json`; la tabla de fuentes dice «Copia conservada»). Una por fuente; si el periodo del dato ya está atrasado lo dicen `stale-*` y `late-*` | Abrir la URL de la fuente; si responde, esperar la próxima corrida del recolector; si no, ver `last_attempt` de la entrada en `data-n8n` / `data-peru` |
| `hazard-feed-down` | Una fuente oficial de avisos (SENAMHI, INDECI/COEN, DHN, IGP, PTWC, NASA FIRMS, USGS, GDACS, CIIFEN, IMARPE) no dio un feed en dos corridas seguidas, con al menos 6 h desde la primera corrida caída de la racha (`downSince` en `news/feeds.json`: así la segunda corrida de un mismo día no cierra el issue de una fuente que sigue caída), ni directo ni por las copias de n8n o del Perú. Cuenta como caída también la copia que n8n arrastra porque el servidor ya no la da (`upstreamDown` en `news/feeds.json`); no cuentan los feeds que no se pidieron (`omitted`: tiempo agotado o servidor ya caído). La fuente del issue es `news-<feed>` | Abrir la URL del feed (`python/enso/news.py`); si cambió de dirección o de formato, actualizar el feed y su prueba; si responde una verificación antirobots, revisar que n8n la siga bajando (`data-n8n`) |
| `feed-stale` | Un feed de noticias responde, pero su entrada más reciente tiene más del doble de su `stale_days` (`python/enso/news.py`) y más días que el hueco más largo entre las entradas que trae (`longestGapDays` en `news/feeds.json`; como mucho se esperan 180 días). Antes de eso es `feed-inactive` (`info`): un medio que publica a rachas. No cuenta las fuentes oficiales de avisos (sin avisos es lo normal; su caída es `hazard-feed-down`). Un issue por feed (fuente `news-<feed>`) que se cierra solo cuando vuelve a publicar o se ajusta el feed | Abrir el sitio del medio (y, en WordPress, `/wp-json/wp/v2/posts?per_page=5&_fields=date,link`): si publica y el feed no, el feed cambió de dirección (categoría o etiqueta renombrada, dominio nuevo) y se actualiza la URL; si el dominio publica otra cosa (cambió de dueño), se quita el feed; si el medio solo publica a rachas, se sube su `stale_days` con la evidencia en un comentario. Revisar también en `data-archive` (`sources/news-<feed>/`) que las copias sean el feed y no una verificación antirobots |
| `degraded-persistent` | Una fuente o un feed lleva degradado más días que su umbral, aunque cada corrida lo anotara solo como «info»: solo llega por la copia de n8n o del Perú aunque el registro lo asigna a Actions (`relay`), solo por el Internet Archive (`archive`), con la lectura anterior de un feed «lector» que no se renueva (`carried`), sin responder (`down`, solo feeds que no son oficiales: los oficiales ya tienen `hazard-feed-down`), con entradas ilegibles o sin fecha (`unreadable`), o con un feed válido pero sin ninguna entrada (`empty`; una capa de avisos de ArcGIS o FIRMS vacía, o un último mensaje del PTWC que es un simulacro, no cuenta: es que no hay avisos). Un feed sin entradas nuevas (`inactive`) se cuenta pero no abre issue aquí: lo abre `feed-stale`, con la cadencia medida del feed. Lo que se pide primero a n8n por diseño (robots.txt sin leer) no cuenta como `relay`; si un feed llegó por una copia, `news/feeds.json` dice por qué no sirvió el pedido directo (`directError`). La cuenta pasa de una publicación a la siguiente en `data/degraded.json` (`python/enso/persistent.py`); el umbral sale de la cadencia de la fuente o del `stale_days` del feed, con los límites de `python/enso/data/degradacion.json`. Fuente del issue: el id de la fuente oficial, `news-<feed>` para un feed oficial de avisos o `feeds-<estado>` para los demás feeds (uno por estado, con la lista). Se cierra solo tras 24 h y dos corridas bien | Ver la causa del estado (el mensaje dice el canal o el error): si Actions dejó de alcanzar el servidor, revisar la sonda semanal y el registro (si el servidor solo responde a un recolector, asignárselo en el registro para que deje de contar); si el feed cambió de forma o de dirección, corregir el lector; si es esperado, apagarlo o ajustarlo en `overrides` de `degradacion.json` |
| `degraded-unchecked` | (info) No se pudo leer `degraded.json` de la publicación anterior: la cuenta de `degraded-persistent` vuelve a empezar (sus issues pueden cerrarse y abrirse de nuevo cuando vuelva a pasar el umbral) | Si se repite, revisar que el sitio publicado responda (`--previous`) |
| `degraded-exception` | La cuenta de degradación persistente falló por un error de programa: se publica la de la corrida anterior sin cambios | Revisar `python/enso/persistent.py` con el mensaje |
| `drift-unchecked` | (info) La fuente respondió, pero no se pudo leer su `sources/<id>.json` de la publicación anterior (sitio caído o archivo roto): hoy su serie no se comparó con la de ayer (`python/enso/drift.py`). Una fuente nueva no lo da | Si se repite, revisar que el sitio publicado responda (`--previous`); mientras tanto la auditoría semanal (`drift-audit.yml`) cubre esas copias |
| `format-changed` | El formato ya no se puede leer | Ajustar el lector en `python/enso/feeds/` y añadir la nueva respuesta a las fixtures |
| `implausible-value` | El lector anotó una advertencia sin dejar de leer la fuente (el mensaje dice cuál): unos pocos valores fuera del rango plausible (en las series mensuales y en el D20 se descartan; con muchos, la fuente pasa a `format-changed`; en la semanal OISST, `cpc-wksst`, se conservan y solo se anotan), o una fecha que falta o no cuadra (`ensodisc:` la fecha de emisión de la discusión de NOAA; `enfen:` la del comunicado en la entrada de WordPress del ENFEN) | Con un valor: compararlo con la fuente y, si es real, ampliar el rango del lector en `python/enso/feeds/`. Con una fecha: revisar el documento y el lector de fechas (`parse_enso_discussion` en `cpc.py`, `parse_enfen_communique` en `peru.py`) |
| `value-beyond-record` | Una serie costera (ICEN del IGP, Niño 1+2 de OISST o ERSSTv6) trae un valor fuera de su rango histórico pero dentro del límite físico (`COASTAL_SST_HARD`, −8 a +12 °C, en `python/enso/feeds/__init__.py`). **El valor se publica**: en un evento récord es justo el dato que no se puede esconder. Antes se descartaba como `implausible-value` y el sitio mostraba el mes anterior como «último» | Compararlo con una fuente independiente (ICEN frente a la media de 3 meses de Niño 1+2 OISST en `sstoi.indices`; Niño 1+2 mensual frente a la semanal `wksst9120.for`). Si coincide, cerrar el aviso como «evento récord»; si no, es un error de la fuente o del lector: informe a la institución (`docs/informe-fuentes-2026-12.md`) |
| `step-beyond-record` | El cambio del último mes de una serie es mayor que cualquier cambio mensual de toda su historia (el umbral sale de la propia serie). Lo típico es un signo perdido o agregado en el mes nuevo (+3,98 → −3,98), que cae dentro del rango y ninguna otra guardia ve. El valor se publica | Abrir el archivo de la fuente y compararlo con otra (ICEN frente a Niño 1+2 OISST; ONI frente a RONI; SOI frente a Tahití y Darwin). Si el salto es real (inicio brusco de un evento), cerrar la incidencia: el mes siguiente ya no avisa |
| `zero-fill` | Dos o más 0,00 exactos al final de una serie: la fuente rellenó los meses sin dato con ceros en lugar de su centinela (−99,99, −999). Se quitan, como el centinela, para que el sitio no publique «neutro» | Confirmar en el archivo de la fuente que son meses sin dato y, si persiste, avisar a la institución (`docs/informe-fuentes-2026-12.md`) |
| `recent-sign-flip` | Un valor ya publicado volvió con el signo cambiado y la misma magnitud (`enso/drift.py`, `_mirrored`). Una revisión normal no da el valor espejo | Comparar la copia archivada de ayer con la de hoy en `data-archive`; si la fuente invirtió el signo, informar a la institución y no confiar en la serie hasta que se corrija |
| `nino34-products-disagree` | Niño 3.4 ERSSTv6 de PSL (`nina34.anom.data`, el que muestra el sitio) y el de CPC (`detrend.nino34.ascii.txt`, el que usa el ONI) son el mismo producto con otra base: su diferencia es una constante por mes del calendario (±0,01 °C en 2015–2026). Un mes de los últimos 24 que se aparta más de 0,10 °C (`drift.offset_breaks`) dice que uno de los dos cambió o está atrasado. Es una nota (`info`): en esos meses se publica el valor de CPC llevado a la base de PSL (`Builder._follow_cpc`), porque con ese archivo CPC calcula el ONI y el RONI. En diciembre de 2026 lo da octubre de 2026: PSL −0,14 °C frente a CPC; el sitio publica 2,78 °C en vez de 2,64 | Comparar los dos archivos y el ONI (si el ONI de CPC cuadra con `detrend`, el atrasado es PSL). Informar a la institución (`docs/informe-fuentes-2026-12.md`, punto 6) y cerrar cuando vuelvan a coincidir |
| `base-mismatch` | Una serie rotulada con una base fija («1991–2020») no promedia cero en esa base en algún mes del año (más de 0,15 en sus unidades, `drift.base_offsets`): el rótulo no dice la verdad. Así se halló en diciembre de 2026 que las anomalías de alisios de CPC venían en base 1981–2010 (hasta +1,11 m/s de media en 1991–2020) | Ver en qué base publica la fuente (su `Readme`) y llevar la serie a la del sitio con `cpc.rebase_anomalies`, o corregir el rótulo. Si la fuente cambió de base sin avisar, anotarlo en el informe de fuentes |
| `icen-uncorroborated` | El último ICEN del IGP se aparta más de 1,0 °C de la media de 3 meses centrada de Niño 1+2 OISST de CPC (`Builder._corroborate_icen`). En 1982–2026 nunca pasó de 1,03 °C (1983) y desde 2000 a lo sumo 0,71 °C (mayo de 2007): uno de los dos archivos trae un error | Comparar `ICEN.txt` con `sstoi.indices` y con el ICEN temporal del informe del ENFEN; si el error es del IGP o de CPC, informar a la institución (`docs/informe-fuentes-2026-12.md`) |
| `history-point-changed` | Un valor antiguo de una serie (antes de sus 24 últimos puntos) cambió más de 1,0 en sus unidades frente a la publicación anterior (`drift.POINT_DELTA`). Una revisión no mueve tanto un mes viejo: es una edición a mano, un renglón corrido o un error de la fuente | Comparar la copia de ayer y la de hoy en `data-archive`; si la fuente corrigió de verdad, cerrar; si no, informar a la institución |
| `series-hole` | Falta en medio de una serie un periodo que la publicación anterior tenía (`drift._holes`): un renglón que el lector ya no entiende (un «−» tipográfico, un número cortado) o que la fuente quitó | Buscar el periodo en el archivo de la fuente; si el renglón está y no se lee, arreglar el lector; si la fuente lo quitó, informar |
| `future-period` | La fuente trae datos con fecha posterior a hoy + 45 días (un año mal escrito). **Se quitan** para que no se publiquen como el dato más reciente (`Builder`, `_drop_future`) | Ver el renglón en el archivo de la fuente e informar a la institución; cuando lo corrija, el aviso desaparece solo |
| `cut-last-line` | La respuesta de una tabla termina en medio de un renglón (sin salto de línea y con números de otra forma que el renglón anterior: «1.» en vez de «1.69»). Se lee sin ese renglón: el mes más reciente puede faltar ese día | Suele ser una descarga cortada: si se repite, revisar el servidor o el recolector que entregó la copia |
| `unread-row` | Un renglón de ONI o RONI con año y valor pero con un trimestre que no existe («SNO 2026»). No se lee; si era el primero o el último, ninguna otra regla lo veía | Ver el renglón en el archivo de CPC; si la errata sigue, informarla |
| `weekly-clim-break` | En la TSM semanal de CPC, la climatología de una semana (TSM − anomalía) salta más de 0,7 °C respecto de la anterior (en 1981–2026 nunca pasó de 0,5): un punto decimal corrido en la anomalía o una TSM editada sin su anomalía | Ver esas semanas en `wksst9120.for` e informar a CPC si el archivo está mal |
| `rain-layer-empty` | La tabla de avisos del SENAMHI tiene un aviso de lluvias (precipitaciones o lluvia, no llovizna) vigente desde ayer o antes, y la capa de precipitaciones de 24 h (`senamhi-lluvias`, del GeoServer del SENAMHI o de GEOSINPAD) responde vacía: el mapa no lo muestra (`observatory.rain_layer_vs_table`). Si la tabla no se puede leer (`senamhi-avisos-unread`; desde el 17-12-2026 es una aplicación cuyo servicio solo responde desde el Perú), la prueba son los mismos avisos meteorológicos del SENAMHI tal como llegan por Telegram y por el COEN, con su vigencia (no los de corto plazo del COEN ni los de temperatura) | Revisar la capa en el GeoServer del SENAMHI y en GEOSINPAD; si sigue vacía, informar al SENAMHI o al INDECI |
| `exception` | Un lector falló por un error de programa, no de formato: la fuente queda sin dato nuevo (`error`) o, con la fuente `news`, no se leyeron las noticias de esta corrida (`warning`) | Revisar la traza en el registro de la corrida, corregir el lector y añadir la respuesta a las fixtures |
| `rebase-failed` | No se pudo llevar ERSSTv6 a la base 1991–2020: la serie larga de Niño 1+2 o 3.4 no se publica en esta corrida | Revisar la respuesta de PSL y `rebase_anomalies` en `python/enso/feeds/cpc.py` |
| `empty-series` | Una serie quedó sin puntos al armarla y no se publica | Revisar la fuente y su lector; si la fuente falló del todo, ver `no-data` |
| `stale-*` (`stale-<serie>`, `stale-weekly`), `official-overdue` | El dato o el comunicado está vencido | Comprobar en la fuente si realmente no hay uno nuevo |
| `late-*` (`late-<dato>`) | El panel de vigencia marca el dato como atrasado: según el calendario de la institución ya debió llegar uno más reciente, o se usó una copia o el último dato conservado. Los vencidos ya tienen `stale-*` u `official-overdue` | Comprobar en la fuente si ya publicó el siguiente; el cálculo está en `python/enso/freshness.py` («Vigencia por vista» en [informes-texto](informes-texto.md)) |
| `newer-communique-unparsed` | Hay un comunicado del ENFEN más nuevo que no se pudo leer | Revisar el PDF y el lector de comunicados |
| `communique-unread` | No se pudo leer el PDF de un comunicado del listado: ninguna ruta lo dio, o lo que llegó no era un PDF legible del número buscado (el mensaje da cada intento). Si es el más reciente, queda pendiente en la consola de documentos | Si aparece `manual-download-needed`, subir el PDF en la consola; si el PDF llegó y no se leyó, revisar el lector de comunicados (`python/enso/feeds/peru.py`) |
| `communique-warning` | El comunicado se leyó, pero sin fecha de emisión o con una fecha que no cuadra con su año | Revisar el PDF y el estado publicado |
| `latest-exception` | La búsqueda del último comunicado falló por un error de programa; queda lo que dio el listado o el comunicado anterior | Revisar la traza de la corrida y `enfen_latest` en `python/enso/observatory.py` |
| `status-unknown` | No se pudo determinar el estado del sistema de alerta del ENFEN en esta corrida | Ver las incidencias del ENFEN de la misma corrida (`unreachable`, `communique-unread`) y el comunicado vigente en la fuente |
| `outlook-unread` | El comunicado trae una perspectiva con magnitud que no se pudo leer (toda o una región): la vista El Niño costero no la muestra. Se repite en cada corrida mientras siga ese comunicado | Revisar la oración en el PDF y las reglas de `python/enso/reports.py` ([informes-texto](informes-texto.md)); con el modelo de lenguaje configurado queda una propuesta para revisión |
| `communique-reread-failed` | El comunicado vigente se leyó con un lector anterior (su `reader` en `sources/enfen-comunicados.json` no es la huella de hoy, `reports.reader_version`: el código de `python/enso/feeds/peru.py`, `python/enso/reports.py`, `python/enso/textnorm.py` y la versión de pypdf) y no se pudo releer desde su copia archivada: la copia no respondió, no es un PDF o es otro comunicado. Se publica la lectura anterior, a la que le puede faltar lo que el lector de hoy sí lee (perspectiva, resumen). Sin este control un comunicado se leía una sola vez: el N° 22-2026 siguió con el resumen roto y sin la perspectiva de Niño 1+2 una semana después de corregido el lector | Abrir la copia archivada que nombra el mensaje (`/data/archive/sources/enfen-comunicados/…`); si falta, subir el PDF del comunicado en la consola de documentos o esperar al próximo comunicado; si es otro número, revisar `latest.archive` |
| `informe-reread-failed` | Lo mismo para el informe técnico que se reutiliza (`informe.reader`): no se pudo releer desde su copia archivada o la relectura no dio ningún valor que pase la validación. Se publica la lectura anterior | Abrir la copia archivada y probar el lector (`python -m pytest -q tests/test_relectura_enfen.py`); si la relectura no valida, ver qué regla la rechaza en `python/enso/reports.py` |
| `feed-titles-unread` | Un feed respondió, pero algunas entradas que su lector reconoce como suyas (un reporte de emergencia del COEN: «REPORTE …», «INFORME DE EMERGENCIA …») tienen un titular de otra forma: salen con el titular tal cual, sin el peligro ni el lugar leídos, y un peligro inducido por el hombre (incendio urbano) podría no filtrarse. El 20 de diciembre de 2026 el COEN pasó a titular con el nombre del archivo («… – 20DIC2026 – … – APURÍMAC (2).pdf») y nada avisó. También avisa de un aviso especial reciente de la DHN (de los 10 primeros del listado) con un título que no se reconoce, que sale como lo escribió la DHN, sin el nivel de cada tramo del litoral, que sale para toda la costa y sin nivel, o de viento con una velocidad o un lugar que no se entiende, que sale para toda la costa. La fuente del issue es `news-<feed>`; `news/feeds.json` lleva `unreadTitles` y `unreadSample` | Ver los titulares del mensaje y ampliar `_COEN_TITLE_RE` en `python/enso/hazardparse.py` con la forma nueva, con una prueba que use el titular real (`tests/test_hazards.py`). En los de la DHN, `_dhn_heading` (títulos) o `_DHN_AV_LITORAL_RE` y `_DHN_AV_FIN_RE` (tramos y final del pronóstico), con el formato nuevo en `FORMATOS` (`tests/test_texto_cortado.py`). En los de viento, agregar la localidad a `COSTA` o la palabra a `KNOWN`, en `python/enso/dhn_viento.py` |
| `informe-*` (`informe-unread`, `informe-exception`, `informe-icen-mismatch`, `informe-number-mismatch`, `informe-probability-sum`, `informe-period-*`, `informe-schema*`…) | El informe técnico del ENFEN no se encontró, no se bajó o no se leyó (`informe-unread`, `informe-exception`), o una parte no pasó la validación (sumas de probabilidades, meses, periodo, saltos, el ICEN del IGP; `informe-number-mismatch`: el número de la portada no es el de su dirección, y se publica el de la portada con el otro anotado). Solo se retiene la parte afectada; sin informe nuevo se conserva el último leído, marcado atrasado | Revisar el PDF (el mensaje da la URL) y `python/enso/reports.py` ([informes-texto](informes-texto.md)); si el PDF no llega por ninguna ruta, subirlo en la consola de documentos |
| `icen-from-informe` (info), `informe-icen-implausible` | El archivo del IGP todavía no trae el ICEN oficial de un mes que el informe técnico ya publicó (22-12-2026: octubre, +5,08, informe N° 22, p. 29). Se publica aparte, con su cita, junto al último del IGP (`latest.informeOfficial`), sin entrar a la serie, y lo reemplaza el del IGP cuando llega. `informe-icen-implausible`: el valor del informe salta más de 1,2 °C por mes desde el último del IGP (el mayor salto de 1950–2026 fue 1,06) o se aparta más de 1,0 °C de Niño 1+2 OISST, y no se publica | Comparar la tabla del informe (el mensaje da la página) con el archivo del IGP y con `sstoi.indices`; si el informe trae una errata, avisar al ENFEN ([informe de errores](informe-fuentes-2026-12.md)) |
| `bsobp-unreadable` | El repositorio del IMARPE listó un boletín semanal (BS-OBP) cuyo PDF no se pudo bajar o leer, o que dice otro número. Queda también en la consola de documentos | Abrir la página del boletín que trae el mensaje, bajar el PDF y subirlo en la consola de documentos; la actualización siguiente lo lee. El issue se cierra solo |
| `bsobp-overdue` | Más de 12 días sin un boletín semanal nuevo en el repositorio del IMARPE (sale cada domingo) | Ver si el IMARPE dejó de depositarlo o cambió el título; si cambió, ajustar `QUERY`/`TITLE_RE` en `python/enso/feeds/imarpe_bsobp.py` |
| `bsobp-unreachable` | El repositorio del IMARPE no listó boletines; se conservan los ya leídos. Entre paréntesis va la causa con el error de red (por ejemplo «conexión: ConnectError: … Name or service not known», que es el DNS) | Ver `repository-unreachable` |
| `repository-unreachable` | El repositorio del IMARPE (`repositorio.imarpe.gob.pe`, DSpace) no sirvió los comunicados o los informes técnicos del ENFEN. La causa va entre paréntesis: `conexión` con el error de red (DNS, plazo, conexión rechazada), `tls` (el certificado no se pudo verificar) o `http-<código>`. Queda abierta mientras dure | Con `conexión`, el servidor no responde a GitHub Actions: las búsquedas del registro (`imarpe-repositorio-enfen`, `imarpe-repositorio-bsobp`) se leen de la copia del Perú cuando la hay. Con `tls`, revisar la cadena con `openssl s_client -showcerts -connect repositorio.imarpe.gob.pe:443` y actualizar `python/enso/data/ca-intermedios.pem` |
| `repository-format` | El repositorio del IMARPE respondió, pero no con la búsqueda o los paquetes de DSpace | Revisar la respuesta y `python/enso/feeds/imarpe_repo.py` |
| `gobpe-unreachable` | gob.pe (publicaciones del SENAMHI, `feeds/gobpe_enfen.py`) no sirvió el listado o el PDF de un comunicado o informe técnico del ENFEN. La causa va entre paréntesis: `conexión` con el error de red, `http-<código>` o `verificación antirobots` (gob.pe empezó a pedir verificación humana: no se evade). Es la ruta directa desde GitHub Actions cuando la DHN pide verificación humana y el recolector del Perú no subió la copia | Abrir `LISTING_URL` de `gobpe_enfen.py` en un navegador. Con `verificación antirobots`, solo quedan la DHN y el recolector del Perú: revisar que este último corra |
| `gobpe-format` | gob.pe respondió algo que no es el RSS de la búsqueda, o lista un comunicado con un PDF que dice otro número (no se usa) | Revisar `LISTING_URL` y `parse_listing` en `python/enso/feeds/gobpe_enfen.py` |
| `listing-stale` | Ningún listado de comunicados del ENFEN respondió en vivo en esta corrida (portal, réplica de la DHN, gob.pe) y la copia más reciente de los recolectores tiene más de 36 h: un comunicado nuevo podría estar publicado sin que el sitio lo vea, y `official-overdue` recién lo diría cuatro días después de la fecha prevista | Ver las incidencias de la misma corrida (`gobpe-unreachable`, `relay-stale`, `unreachable`) y abrir el listado de la DHN y el de gob.pe en un navegador |
| `month-unread` | GODAS (`cpc-godas-d20`): CPC respondió pero un mes no se pudo leer; se publica sin ese mes | Si se repite, revisar el archivo `godas.M.AAAAMM.grb` que nombra el mensaje |
| `history-old` | GODAS: el histórico `python/enso/data/godas-d20.json` tiene más de 12 meses de atraso | Regenerarlo (ver «Histórico de D20» abajo) |
| `bsobp-exception` | La lectura del boletín semanal falló por un error de programa; se conserva lo publicado | Revisar la traza y `python/enso/feeds/imarpe_bsobp.py` |
| `escenario-unreachable` | La lista o la tabla de escenarios del SIGRID (CENEPRED) no respondieron directo ni llegaron por las copias de n8n o del Perú; «Mi zona» sigue con el escenario publicado, marcado como conservado | Abrir https://sigrid.cenepred.gob.pe/sigridv3/escenarios: si responde, ver los intentos en `sources` del run-report y si robots.txt o una verificación cortaron el pedido; si el SIGRID está caído, esperar |
| `escenario-format` | La lista o el ZIP del escenario cambiaron de forma (columnas, niveles, ubigeos, hojas, menos de 1 800 distritos, o llegó una página en vez del ZIP); no se adivina y se conserva el publicado | Bajar el ZIP desde la página de escenarios, abrir el «Diccionario de datos» y ajustar `HAZARDS` o las reglas de `python/enso/cenepred_escenario.py`; nunca adaptar el lector a un archivo que no se revisó |
| `escenario-newer-unread` | La lista trae un escenario distinto del publicado (más nuevo o el que entra en vigencia) y su tabla no llegó; se muestra el anterior | Como `escenario-unreachable`; si el ZIP del número nuevo da 404, el CENEPRED aún no lo subió: se resuelve solo |
| `escenario-vencido` | Ningún escenario de la lista está vigente ni por empezar: se muestra el que venció último, y «Mi zona» lo dice | Revisar la página de escenarios: si el CENEPRED dejó de publicar, avisar en el sitio; si cambió de lista (otro peligro u otro nombre), actualizar `LIST_URL` |
| `escenario-seed` | No había escenario en la publicación anterior y no se pudo leer el SIGRID: se publica la copia incluida en el sitio (`public/assets/capas/escenario-distritos.json`) | Normal en el primer despliegue o en un hosting nuevo; si se repite, ver `escenario-unreachable` y regenerar la copia con `python -m tools.build_escenario_distritos` |
| `boletin-edicion` | Informativo: número de la edición del boletín y cuántos cambios trae (y si alguno es inmediato) | Nada ([boletin](boletin.md)) |
| `boletin-sin-anterior` | No se pudo leer el boletín publicado (el sitio no respondió): la numeración de ediciones vuelve a la N° 1. El correo de n8n lo reconoce por la fecha y manda el boletín completo | Nada, salvo que se repita: revisar que el sitio responda ([boletin](boletin.md)) |
| `correccion-invalida` | Una corrección de `config/correcciones-boletin.json` está mal escrita; no se publicó. El mensaje dice qué le falta | Rehacerla con `python -m tools.corregir_aviso` ([pasos](#corregir-un-aviso-ya-mandado)) |
| `correccion-sin-arreglo` | El boletín todavía muestra el aviso con el nivel equivocado, así que la corrección espera y nadie la recibió | Arreglar el dato; la corrección sale en la publicación siguiente ([pasos](#corregir-un-aviso-ya-mandado)) |
| `reporte-sin-fecha` | Uno o más reportes de daños del INDECI de las últimas 72 horas no dicen «Ocurrió el …» en una forma que el sitio lea, o dan una fecha que no puede ser (todavía no llega, o es de hace un año). El Boletín no los cuenta entre las emergencias de esas horas y dice aparte que no tienen fecha legible | Abrir el reporte que nombra el mensaje. Si la fecha está escrita de otra forma, agregarla a `_OCCURRED_RE` (`severity.py`) con su prueba. Si el INDECI la escribió mal, no hay nada que hacer: sale de la lista a las 72 horas |
| `correccion-vieja` | Después de escribir la corrección y antes de publicarla, el boletín dijo un nivel más alto (o el mismo, en un cambio importante): saldría contando menos de lo que se dijo, así que espera | Repetir la orden para ese aviso ([paso 6](#corregir-un-aviso-ya-mandado)) |
| `boletin-exception` | El armado del boletín falló por un error de programa; la publicación sale sin `boletin.json` y la pestaña Boletín lo dice. El correo de n8n no manda nada (el último boletín envejece y, pasadas 36 h, su flujo falla) | Revisar la traza y `python/enso/boletin.py` |
| `catalogo-exception` | No se pudo armar la lista de todas las fuentes (`catalogo-fuentes.json` y su CSV) por un error de programa; la publicación sigue y Metodología dice que la lista no está disponible | Revisar la traza y `python/enso/catalogo.py` |
| `escenario-exception` | La lectura del escenario falló por un error de programa; se conserva lo publicado | Revisar la traza y `python/enso/cenepred_escenario.py` |
| `news-degraded` | Menos de la mitad de los feeds de noticias pedidos están activos | Revisar `news/feeds.json` (qué falló en cada uno) |
| `team-csv-failed` | No se pudo armar `news/eventos-noticias.csv` (las notas en el esquema del equipo de prevención); la publicación sigue sin ese archivo | Ver el error en el mensaje; suele ser el ICEN del IGP sin texto o un cambio en `news_equipo.py` |
| `alerts-places` | Sin noticias en esta corrida, las alertas de la publicación anterior no se pudieron volver a ubicar: quedan con el lugar con que se guardaron | Ninguna si es aislada; si se repite, revisar la traza |
| `overrides-http`, `overrides-down` | La consola de lugares (`/api/geo/overrides`) respondió con error o no respondió: se usan las correcciones de la publicación anterior | Revisar la Function y `GEO_OVERRIDES_URL` ([despliegue-cloudflare](despliegue-cloudflare.md)) |
| `overrides-rejected` | Algunas correcciones de lugar de la consola traen códigos inválidos y no se aplicaron | Revisarlas en la consola de lugares ([georreferenciacion](georreferenciacion.md)) |
| `override-held-warning` | Una cuenta de la consola que no administra pidió cambiar el lugar de un aviso oficial de los últimos 7 días: no se aplicó y el aviso sigue con el lugar automático. El mensaje nombra el aviso, no la cuenta, o la consola todavía no dice de quién es (el mensaje lo aclara: basta publicar otra vez) | Quien administra la revisa en «Registro de cambios» de la consola y, si el lugar está mal, lo corrige con su cuenta. Si nadie del equipo la hizo, cambiar la clave de esa cuenta ([georreferenciacion](georreferenciacion.md)) |
| `override-moved-warning` | La cuenta que administra cambió el lugar de un aviso oficial de los últimos 7 días, y se aplicó | Comprobar que fue a propósito. Si no, deshacerla en la consola y cambiar esa clave |
| `no-data` | La fuente falló y no hay un dato anterior que conservar (`critical` si la fuente es crítica) | Si la fuente es crítica, no se despliega |
| `previous-unreachable` | La fuente falló y tampoco se pudo leer su último dato (`sources/<id>.json`) de la publicación anterior, porque el sitio falló o no respondió tras sus reintentos: esta publicación sale sin dato de la fuente | Revisar el sitio publicado y la fuente; la corrida siguiente vuelve a intentarlo |
| `archive-carry-failed` | La publicación anterior tenía una copia archivada (el mensaje da la ruta) que no se pudo volver a leer: esta publicación sale sin ese enlace «copia archivada» | Revisar el sitio publicado; la copia original sigue en la rama `data-archive` |
| `coen-feed-gap` | Entre lo último que conocía la publicación anterior y lo más antiguo de la lectura de hoy hay un tramo del que no se leyó ninguna publicación del COEN: los reportes de ese tramo no están en el sitio. El feed solo guarda unas 4 horas de un día con emergencias y el recolector del Perú lo copia una vez por noche con sus páginas anteriores (grupo `coen-paginas`). El aviso sigue hasta que una copia cubra el tramo o pasen 72 horas | Ver en el `index.json` de `data-peru` si están las páginas `?paged=2` en adelante y cuál falló. Si no hay ninguna, el equipo tiene un kit anterior: `otras-acciones/ACTUALIZAR`. Para recuperar un tramo de más de 72 horas, una corrida a mano con `ENSO_COEN_BACK_HOURS=120` ([servidor-peru](servidor-peru.md)) |
| `coen-documents-failed` | Faltan por leer más PDF del COEN (y más de 3) que los ya leídos de sus publicaciones de las últimas 36 horas, en esta corrida o en una anterior: la página o el PDF no respondió, no es un PDF, enlaza el de otra publicación (`no-coincide`), o el portal solo responde desde el Perú (desde el 21-12-2026) y el recolector no trajo su copia. Esos avisos y reportes quedan con el lugar de su titular, o sin departamento; un aviso meteorológico sin la vigencia de su PDF queda además sin nivel (`idesep-unread`) | Ver `news/documentos.json` en el sitio publicado (estado y error de cada enlace); si dice «sin copia del Perú», ver el grupo `coen-docs` en `logs/recolector.log` del equipo (lo trae el kit 4: `otras-acciones/ACTUALIZAR`). Un PDF que respondió y no se pudo leer se reintenta hasta 3 veces; un portal caído no gasta intentos. Si el COEN cambió su sitio, revisar `python/enso/documentos.py` ([mapa-alertas](mapa-alertas.md)) |
| `archive-too-large` | Un documento supera el límite de la copia archivada: se publica sin copia | Si el documento importa, guardarlo a mano en `data-archive`; el enlace a la fuente en vivo sigue publicado |
| `alerts-unread` | Ninguna fuente de alertas de peligros respondió (`error`): el mapa y la lista de alertas no se actualizaron | Ver las incidencias de cada fuente de alertas de la misma corrida y el estado de la red de Actions |
| `alert-source-down`, `alert-source-format` | Una fuente de alertas vigilada (las del SENAMHI y el COEN del INDECI) no respondió, o respondió con otra forma | `down`: normalmente es temporal. `format`: revisar el lector de la fuente (`python/enso/news.py`, `hazardparse.py`) |
| `llm-extract-unavailable` | El extractor con modelo de lenguaje (flujo de n8n) no respondió cuando el lector fijo falló: no queda propuesta para revisión | Revisar el flujo «ENSO · Extractor de informes (OpenAI)» en n8n y los secretos `ENSO_LLM_EXTRACT_URL` y `ENSO_LLM_EXTRACT_TOKEN` ([n8n](n8n.md)) |

## Histórico de D20 (GODAS)

`python/enso/data/godas-d20.json` guarda el D20 mensual de 1980 en
adelante y su climatología 1991–2020. Cada corrida lee de CPC solo los
meses posteriores al último guardado (≈6,5 MB por mes, hasta 24 meses: el último
guardado y los más recientes). Un mes ya leído en la publicación anterior que
terminó hace más de 60 días no se vuelve a bajar: un pedido de 1 byte comprueba
que el archivo siga ahí (el último mes guardado se vuelve a bajar los lunes).
Una vez al año, o si CPC reprocesa GODAS, conviene regenerarlo:

```bash
cd python
python -m tools.godas_d20_climatology --cache /tmp/godas-cache   # ≈5 min, ≈3,6 GB descargados
```

y revisar en el diff que la climatología no haya cambiado más de 1–2 m.
CPC responde 403 a algunos índices `.grb.inv` (2024-09, 2024-10); por eso
el código no los usa y recorre los mensajes del propio GRIB.

## Barrido del sitio con un navegador

`python -m tools.barrido --base https://enso-peru.pages.dev/` abre cada pestaña en las versiones A y B, en
escritorio y en teléfono, y toca cada control (enlaces internos, botones, plegables, listas, campos). Informa un
control que lanza un error de JavaScript, uno que no se puede tocar porque otro elemento lo tapa (aun centrado en la
pantalla), uno que no hace nada (ni cambia la página, ni la ruta, ni lleva el foco a otro lado, ni abre un diálogo,
una ventana o una descarga), las peticiones que fallan y, en el teléfono, lo que se toca y mide menos de 24 × 24 px
(WCAG 2.2, 2.5.8; los enlaces dentro de una frase y las formas de los mapas, que tienen su tabla al lado, están
exentos).

- «No hace nada» se juzga solo en botones, enlaces y plegables: una lista o una casilla puede guardar un ajuste que
  se usa después (la velocidad del mapa se aplica al pulsar «Reproducir»), así que en ellas solo cuentan los errores.
- Un «no hace nada» se confirma antes de informarlo: se vuelve a abrir la página, se busca el mismo control por su
  etiqueta, texto y destino (los números se corren cuando cambia lo que se pinta) y se toca otra vez con 1,5 s de
  espera. Sin eso, un sitio lento o el estado que dejó el toque anterior daban falsos «sin efecto». Un botón ya
  pulsado de un grupo de opciones (`aria-pressed`, `aria-selected`) y la pestaña actual no se juzgan.
- Cada recarga abre la página como la primera vez: repone el `localStorage` de la primera carga (lo que un toque
  guardó, como la vista elegida en la Memoria, abriría otra cosa) y vuelve arriba. Lo que quedó arriba de la pantalla
  después de bajar se sigue tocando, y el desplazamiento que hace el navegador para llegar a un control no cuenta como
  su efecto. Sin eso, la primera versión perdía la pista: en la Memoria tocaba 18 de 139 controles.
- Un plegable que el toque abrió se vuelve a cerrar: un menú que se abre encima (como «Más» del Boletín) taparía
  los controles siguientes.
- No toca lo que manda correo, inicia sesión o escribe datos, ni los enlaces externos (los cuenta).
- Sigue el enlace «Tablero» sin cuenta: responde él mismo 401 a `/api/tablero/me` y no lo cuenta como falla.
- No se mide a sí mismo: marca «No participar en la medición» y corta `/api/ab/e` y `/api/uso/e`.
- Salida: 0 sin problemas, 1 con problemas (listados), 2 no se pudo hacer (sitio caído, sin navegador).
- Toda la matriz tarda cerca de una hora en serie; `--rutas zona,boletin --versiones B --pantallas telefono`
  acota. `--json` guarda el detalle.
- Pruebas: `python/tests/test_barrido.py` (controles rotos puestos a propósito: uno que lanza, uno sin efecto, uno
  tapado y uno de 16 px; y páginas que andan, donde no debe informar nada).

## Enlaces de las fuentes

Junto a cada fuente el sitio muestra un enlace para personas: la página de la fuente («fuente en vivo», `home` en
`registry/sources.json`) o su documentación (`docs` de cada fuente oficial en `python/enso/observatory.py`). Un enlace
roto no rompe ningún dato, así que nadie lo veía: la documentación de PSL para Niño 1+2 y Niño 3.4
(`/data/timeseries/month/DS/NINO12/`) respondía HTTP 200 con «Page Not Found» y la portada de `feeds.bbci.co.uk`, 404.

`python -m tools.check_links` (cada lunes, job `links` de `probe-sources.yml`) pide cada enlace y lo clasifica: `ok`,
`roto` (404/410 u otro 4xx que no es un bloqueo), `soft-404` (HTTP 200 con «no encontrada» en el `<title>` o el primer
`<h1>`, o una página de documentación que no nombra el archivo que documenta, `MENTIONS`), y los que no dicen nada
(`bloqueo`, `5xx`, `sin-respuesta`: las páginas del Estado peruano no responden fuera del Perú; `404-general`: la
portada del servidor también da 404, como `news.un.org` a la red de GitHub). Sale con 0, 1 (hay
rotos: abre o actualiza el issue «[datos] Enlaces rotos en las fuentes») o 2 (no respondió nada). El issue se cierra solo
cuando una corrida sale con 0 y ninguno de los enlaces que reportó quedó «sin comprobar»: un 5xx, un bloqueo o un
timeout no prueban que el enlace se arregló, así que el issue sigue abierto hasta que responda.

Para corregir uno: el `docs` de la fuente (`observatory.py`) o el `home` del feed (`Feed.home` en `python/enso/news.py`;
sin él, la portada del servidor del feed), luego `python -m tools.build_registry` y `node n8n/build.mjs`. Límite
conocido: una página que se arma en el navegador y muestra «no encontrada» solo después (la de PSL) no se ve en el
HTML; para esas, `MENTIONS` exige que el HTML nombre el archivo documentado.

El mismo paso corre `python -m tools.umbrales_enlaces`, que revisa los enlaces de la página de umbrales de los expertos
(`docs/tablero/auditoria/umbrales/fuentes.json`) y busca dentro de cada reporte la cifra que la página cita
(`que-dice.json`): `cambio` es un reporte que abre y ya no la dice; `otro-tipo`, una página de aviso donde iba un PDF.
Antes de publicar una versión de esa página: `node arreglos.mjs entrada.html salida.html` y luego
`node prueba-pagina.mjs publicada.html salida.html`, en esa carpeta. La segunda la abre en un navegador, en computadora y
en teléfono, con dos pestañas, y dice qué ficha cambió o perdió su fuente o sus capturas.

## Control de estaciones

`estaciones.yml` termina bien aunque haya avisos: el documento salió y cada aviso queda escrito en la corrida y en
`avisos`. Termina en rojo si no pudo hacer el documento; el anterior sigue en la rama. Método en
[estaciones-y-rios](estaciones-y-rios.md).

Un solo issue, con la etiqueta `incidente-datos`, dice qué mirar (`.github/scripts/estaciones-vigila.cjs`). Se abre si falla
una parte de la corrida, si `pluviometros.json` pasa 36 horas sin renovarse (lo ve `watchdog.yml`, cada 6 horas) o si hay un
aviso que no se arregla solo. Se cierra solo con la primera corrida buena. No conviene dejarlo: el SENAMHI borra cada día de
lluvia a los 15 días.

Las 31 capas tal como llegaron están 90 días en el artefacto `capas-senamhi` de cada corrida. Si el lector leyó mal, se
corrige y se vuelven a leer, una noche por vez y desde la más antigua, sobre el archivo de antes del error: `python -m
enso.estaciones.revisa --archivo CARPETA --salida p.json --capas CAPAS --ahora HORA`, con la hora de esa corrida y su zona
(`2026-12-25T02:15+00:00`).

| Código | Qué pasó | Qué hacer |
|---|---|---|
| `capa_sin_respuesta`, `capa_ilegible`, `capa_corta` | El SENAMHI no dio una de las 31 capas en tres lecturas seguidas, o la dio rota o con menos de 200 estaciones | Nada si es un día: la corrida siguiente vuelve a leer los 15. Si sigue, el aviso trae lo que contestó el servidor |
| `filas_vacias` | Una capa trae estaciones sin datos o sin lugar. Esas filas no se usan; las demás sí | Nada si es una noche. Si se repite, abrir la capa que nombra el aviso y ver qué estación es |
| `capas_en_movimiento` | Se leyó hasta ocho veces, con un minuto en medio, y nunca hubo dos lecturas seguidas iguales. No se guardó nada. La copia de esa noche en el artefacto lleva la marca `no-quietas.txt`, y `--capas` no la acepta | Nada si es una noche: las capas duran 15 días en línea. Si se repite, abrir dos veces una de las que nombra el aviso y ver qué cambia. Si es la hora en que el SENAMHI las corre, mover la de la corrida; si cambia algo que no es lluvia, sacarlo de `_dicen_lo_mismo` en `revisa.py` |
| `faltan_codigos` | Muchos pluviómetros llegaron sin su código, o con uno que traen dos series. Se siguen por el lugar, porque ya se conocían | Nada si es un día; si sigue, ver si el SENAMHI cambió las capas de sumas, que son las que traen el código |
| `sin_dueno` | Muchos valores sin código en lugares con dos pluviómetros: no se sabe de cuál son y esa noche no se guardan | Lo mismo. A los 15 días esos valores ya no se pueden recuperar |
| `codigo_repetido` | La primera noche, sin registro propio, hay códigos que están en dos lugares. Esos no se guardan. Las demás noches se siguen por el lugar | Ver en las capas del artefacto si el código llega cortado o copiado de otro; si cambió la forma, corregir `lee_sumas` en `lluvia.py` |
| `codigos_cambiados` | Muchos pluviómetros traen otro código, el mismo en otro lugar, o uno nuevo al lado de otro que falta. No se guarda ninguno de esos, para no contar dos veces la misma lluvia | Comparar `aparatos.csv` con las capas del artefacto. Si cambió la forma del código (un prefijo, minúsculas), corregir `lee_sumas` en `lluvia.py`; si son otros códigos, cambiarlos en `aparatos.csv` y en `lluvia/`. Hay 15 días para hacerlo |
| `sumas_no_cuadran` | En muchos pluviómetros los días no dan la suma publicada: el SENAMHI dejó las capas a medio correr, o cambió cómo suma. Los días que el archivo no puede comprobar esperan, y donde hay dos aparatos no se guardan los de esas semanas. La primera vez, sin archivo, se guardan | Nada si es una noche. Si se repite, esperan todos los días nuevos: ver en las capas crudas cómo suma ahora la semana, corregir `lee_sumas` o `_cuadra` en `lluvia.py` y volver a leer, desde la primera noche, los artefactos `capas-senamhi` (duran 90 días) con `--capas` y `--ahora` |
| `se_repite` | Uno de los avisos que se arreglan solos salió en 3 de las últimas 5 noches | Mirar ese aviso en esta tabla: ya no se está arreglando solo |
| `fuera_del_pais` | Una estación con coordenadas fuera del Perú. No se usa | Nada; si son muchas, ver si el SENAMHI cambió las coordenadas |
| `valor_imposible` | Una lluvia negativa, de más de 700 mm o que no es un número. Queda como hueco | Mirar si se repite en la misma estación |
| `capas_a_medias` | Unas capas eran de hoy y otras de ayer, aunque las dos lecturas salieran iguales. Una capa sin prueba de su día no se guarda y espera a la noche siguiente | Nada si es una noche. Si se repite y faltan sumas (`capa_sin_respuesta` de una `ac07d`), un día casi sin lluvia detuvo el archivo: sigue solo cuando el SENAMHI las repone, y a las 15 noches ese día se pierde. También espera un día corregido si llueve tan poco que ningún otro confirma la fecha. Si además sale `sumas_no_cuadran`, el SENAMHI pudo corregir un día sin rehacer su suma: comparar ese día con la copia cruda. Si se repite a la misma hora, mover la de la corrida. Si dura más de una semana, rehacer el archivo desde las copias de `capas-senamhi`, como dice arriba |
| `capas_sin_renovar` | El último día publicado tiene más de 3 días | Abrir el mapa del SENAMHI y ver si está detenido |
| `satelite_ilegible`, `satelite_incompleto` | Falta el satélite de un día. Se juzga solo con las vecinas. La segunda noche ya queda en `notas` | Nada; si son varios seguidos, ver si CMORPH2 cambió de dirección |
| `dia_contra_satelite` | Toda la red contradice al satélite un día. Ese día no cuenta | Mirar la capa de ese día: suele ser una carga en ceros |
| `sin_dias_validos` | Toda la red contradice al satélite en todos los días de la quincena. No se señala ninguna estación | Ver si CMORPH2 o las capas cambiaron de unidad o de día |
| `red_contra_satelite`, `modelo_fuera_de_rango` | La quincena entera no se parece a lo esperado | No usar los señalamientos de ese día hasta entenderlo |
| Error `FechaDudosa` | Nada confirma a qué día corresponde cada capa, o la fuente cambió de unidad | Comparar una capa con lo archivado antes de volver a correr |
| Error `CodigosPerdidos` | La primera noche del archivo, y muchos llegaron sin código o con uno repetido | Volver a correr cuando los traigan: sin registro propio no se puede saber quién es quién |
| Error `SinDatos` | No llegó ninguna capa, cambiaron de forma, o no se reconoce a casi ningún pluviómetro | Ver el mensaje: nombra el campo que falta o el código de esta tabla |

`notas` guarda lo normal de esta red: `dos_aparatos` (días que no se pudieron atribuir a uno de los dos de un sitio),
`varios_codigos` (más de dos en un sitio) y los cuatro de códigos y sumas cuando son pocos, hasta el 2 % de la red. Un
pluviómetro con otro código en un lugar conocido, o que se mudó, espera en `espera.csv` y entra solo la tercera noche.

## Cuando una fuente no responde

Un rechazo se diagnostica antes de cambiar de fuente. El 30 de diciembre de 2026 se dio por cerrada a OSINERGMIN con un solo 403: el pedido
llevaba el nombre de fábrica de una herramienta, y con el nuestro la página respondió 200 desde GitHub y desde el Perú. La regla está en
`AGENT.md` («When a source refuses us»).

**Dónde mirar.** [`registry/RUTAS.md`](../registry/RUTAS.md) lista las fuentes que no responden en todas partes: su causa, la ruta que se
usa, el último día que respondió bien y a quién le toca. Se escribe sola con cada medición. La misma causa va al final del aviso
`unreachable`, en el registro de la corrida del Tablero y en `failures` del latido del recolector del Perú.

| Causa | Qué se midió | Qué hacer |
|---|---|---|
| Solo responde en el Perú (`fuera-del-peru`) | La rechazan fuera del Perú, o un servidor peruano no contesta ahí, y responde en el Perú | La lee el recolector del Perú: nada, si está en su lista |
| No acepta nuestro programa (`nombre-del-programa`) | Rechaza nuestro nombre en los dos lugares | No insistir ni cambiar de nombre. Buscar otra fuente oficial con la misma medida o pedir acceso |
| Pide una autorización que no tenemos (`pide-autorizacion`) | 401, 407 o un texto que dice que no está autorizado | Pedir acceso a la institución |
| Pide comprobar que no somos un robot (`comprobacion-de-robots`) | Muestra una comprobación, también con un 200 | No pasarla. Bajar el dato a mano o usar otra fuente oficial |
| Su servidor falló (`falla`) | Error de su servidor, plazo vencido o conexión cortada | Esperar la corrida siguiente. Si sigue tres días, abrir la fuente |
| Respondió otra cosa (`cambio-de-formato`) | Respondió, y no era el dato | Abrir la fuente y ajustar el lector |
| Su dirección ya no existe (`direccion-equivocada`) | 404, 410 o un nombre que ya no existe | Buscar la dirección nueva en la página de la institución |
| Falta saber por qué (`sin-diagnostico`) | Solo se midió desde un lugar, o los dos no coinciden | Volver a medirla desde los dos antes de darla por perdida |

**Agregar una que rechazó.** Si no está en el registro, va en `registry/candidatas.json` con la ruta que se usa en su lugar, el respaldo y la
evidencia: desde dónde se pidió, con qué nombre y qué día. Con `"sonda": true` se mide sola: cada semana desde GitHub y cada noche desde el Perú.

**Medir ahora.** Actions → `probe-sources` → Run workflow mide desde GitHub. La medición queda en la corrida, en el archivo `medicion`, aunque las
pruebas fallen o se corten. Desde el Perú mide el recolector en su corrida de la noche.

## Recuperación

- **Relanzar a mano:** Actions → `observatory` → Run workflow. La opción
  `archive_save` pide copias nuevas al Internet Archive.
- **Probar sin red:** ver el README (publicación con `--fixtures`).
- **Volver a una publicación anterior:** ver
  [Volver a una publicación anterior](#volver-a-una-publicación-anterior). Si lo que está mal es un aviso que ya salió por
  correo, ver [Corregir un aviso ya mandado](#corregir-un-aviso-ya-mandado).
- **Fuente que cambió de URL:** editar su entrada en `SOURCES` y añadir la
  URL nueva al principio de la lista; las anteriores quedan como respaldo.
- **Conflicto en `registry/sources.json` o `n8n/dist/`:** son archivos
  generados y se resuelven regenerándolos, nunca a mano. Resolver antes los
  demás conflictos (también `registry/reachability.json`, del que sale el
  registro), tomar cualquiera de las dos versiones (`git checkout --theirs --
  registry/sources.json n8n/dist`), correr `cd python && python -m
  tools.build_registry` y, desde la raíz, `node n8n/build.mjs` (sin las
  variables `N8N_*_CRED_ID`, para que salga igual a la copia versionada), y
  hacer commit. `python/tests/test_registry.py` (`build_registry --check`) y
  `n8n.yml` (`node n8n/build.mjs --check`) fallan si quedan desactualizados.
- **Respuestas originales:** la rama `data-archive` guarda cada respuesta
  nueva por fuente y SHA-256, útil para reconstruir o añadir pruebas. Una
  respuesta igual a una que ya tiene (mismo SHA-256 en la misma fuente) no
  se vuelve a guardar con otra fecha. El job `archive` corre solo en `main` (una corrida
  de prueba en otra rama no agrega notas a la copia del histórico), baja solo la lista
  de archivos y `sources/news` (copia parcial: la rama crece cada día) y no
  sube un commit que borre archivos. Para mirar la rama entera:
  `git fetch origin data-archive && git switch data-archive`.
- **El histórico de noticias, en partes.** `news/items.jsonl`, `news/items.csv` y
  `news/eventos-noticias.csv` crecen cada día (el histórico, ~0,5 MiB por día: 20,6 MiB el
  30 de noviembre de 2026) y Cloudflare Pages no sirve un archivo de más de 25 MiB: un
  despliegue con uno así falla entero. Se publican en partes de hasta 10 MiB
  (`news/partes/items-001.jsonl`, …; un CSV repite su encabezado en cada parte) con un
  índice, `news/partes.json`, que da el tamaño, las líneas y el sha256 de cada una. Solo la
  última parte crece; las cerradas no cambian. Las URL de siempre siguen sirviendo el archivo
  entero: una función de Pages (`functions/data/news/*.js`) une las partes al vuelo, y corta
  la respuesta con error si una falta o no coincide con el índice. Para reunirlas a mano
  (copia local o bajada del sitio): `python -m enso.partes <carpeta data/> news/items.jsonl`.
  La corrida siguiente lee la publicación anterior por el índice; si una parte no coincide, el
  histórico se da por no leído (`news-history-missing`, con el motivo) y se rehace con la copia
  de `data-archive`, nunca con un histórico más corto. Con `DEPLOY_TARGET=github-pages` no hay
  funciones: ahí solo existen las partes.
- **Quitar una nota del histórico de noticias**: con la lista de notas retiradas. Ver
  [Retirar una nota a pedido de una persona](#retirar-una-nota-a-pedido-de-una-persona).

## Volver a una publicación anterior

Sirve cuando un cambio rompió el sitio o publicó algo equivocado y el arreglo va a tardar. Con la publicación anterior en
línea, el sitio deja de actualizarse y no sale ningún aviso nuevo por correo, tampoco los verdaderos: no lo deje así más de un
día, y arregle cuanto antes si hay un aviso rojo en curso.

1. **Pare el correo.** En n8n, flujo del boletín, nodo **Configuración**, `send` en `false`, y guarde (en n8n 2.x, también
   publique). Si está abierta la incidencia `n8n-flow-old` del boletín, este paso no se puede saltar: el flujo viejo toma una
   edición de número menor por una serie nueva y, cuando el sitio siga desde ahí, le manda el boletín completo a todos.
2. **Elija a cuál volver.** En Cloudflare → Workers & Pages → `enso-peru` → **Deployments**, cada despliegue dice «publicación
   20261225T0126Z-…» y tiene su propia dirección. Ábrala y compruebe ahí que lo que está mal todavía no lo estaba.
   Anote esa dirección y también la del despliegue equivocado: el paso siguiente la usa.
   Si después de esa fecha se [retiró una nota](#retirar-una-nota-a-pedido-de-una-persona), la publicación de antes la trae de vuelta:
   elija una de después del retiro. Cuándo se fusionó cada uno, en la misma hora y con el mismo formato que «20261225T0126Z»
   (primero ponga su copia al día: la lista de retiros es la de `main`):

   ```
   git switch main && git pull
   TZ=UTC git log --first-parent -m --date=format-local:%Y%m%dT%H%MZ --format=%cd origin/main -- config/noticias-retiradas.json
   ```

   Esa hora no basta: la de la publicación se pone al terminar la corrida, que pudo empezar antes de la fusión. Compruébelo en el
   despliegue que eligió, desde `python/` y con la clave en `RETIRADAS_CLAVE`. Debe decir «0 reapariciones»; si le falta un
   archivo o su copia de la lista está vacía, dice que no revisó nada:

   ```
   read -r sitio                                  # pegue su dirección, https://<id>.enso-peru.pages.dev
   d=$(mktemp -d) && mkdir "$d/news" "$d/geo"     # una carpeta nueva cada vez: una bajada que falla no deja ver la de antes
   for f in news/items.jsonl news/items.csv news/clusters.json geo/items.json; do curl -fsS "$sitio/data/$f" -o "$d/$f" || rm -f "$d/$f"; done
   python -m tools.retirar_nota --revisar "$d"
   ```

   Si no hay ninguna buena, el error es más grave que la nota y el arreglo tarda horas, vuelva igual, y al terminar borre ese
   despliegue.
3. **¿Lo equivocado ya salió por correo?** Escriba ahora la corrección ([abajo](#corregir-un-aviso-ya-mandado)). Después de volver
   atrás, las ediciones equivocadas ya no están en el sitio y la herramienta no las encuentra: habría que darle la dirección del
   despliegue equivocado con `--boletin`. Guárdela en el mismo PR que el arreglo.
4. **Pare lo que publica, en este orden.** Actions → `watchdog` → ⋯ →
   [**Disable workflow**](https://docs.github.com/es/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows) (si no,
   el vigilante vuelve a activar la actualización). Después cancele las corridas de `observatory` en marcha o en espera.
5. **Vuelva**, por una de las dos vías:
   - **Cloudflare**, para cualquiera de los últimos 30 días: en ese despliegue, ⋯ →
     [**Rollback to this deployment**](https://developers.cloudflare.com/pages/configuration/rollbacks/). Vuelven también las
     funciones (`/api/*`) de ese día. No cambia ninguna incidencia.
   - **GitHub**, para los últimos 3 días, también desde el teléfono: abra la corrida de `observatory` de esa publicación y
     [repita solo el trabajo](https://docs.github.com/es/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs) `deploy`
     (**Re-run job**). Tarda de 2 a 8 minutos. No repita la corrida entera: volvería a leer las fuentes con el código viejo.
     Al terminar empieza `despues-de-publicar`: no toca las incidencias, porque ve que otra corrida más nueva ya terminó, y corre las
     pruebas sobre la publicación a la que volvió. Para una publicación del 28 de diciembre de 2026 o de antes use Cloudflare: GitHub
     repite cada corrida con el flujo de su commit, y el de entonces cerraba las incidencias de ahora.

   No suba una carpeta a mano en Cloudflare: así se pierden las funciones.
6. **Desactive `observatory`** (⋯ → **Disable workflow**). Sin esto, la corrida siguiente o la próxima fusión vuelve a publicar
   lo que está mal. Después mire `watchdog`: si empezó una corrida programada desde el paso 4, lo volvió a activar (trabajo
   `keepalive`), y él activaría `observatory`. Desactívelo otra vez y cancele esa corrida. Cancele también lo que haya empezado o esté en
   espera en `observatory` desde el paso 4: desactivarlo no lo detiene. `tablero` pide una publicación si el SENAMHI tiene un pronóstico más
   nuevo que el del sitio, y eso pasa en cuanto se vuelve a una publicación de otro día. Con `observatory` desactivado, su trabajo
   `pronostico` puede salir en rojo hasta el paso 8: no es otra falla.
7. **Compruebe**, desde `python/`: `python -m tools.verify_live --base https://enso-peru.pages.dev/ --expect <publicationId>`.
   Mire también en el sitio lo que estaba mal, y que `/api/boletin/estado` diga `"enabled":true`.
8. **Arregle y siga.** Fusione el arreglo, o un PR que revierta el cambio, con la corrección si la hay. Active `observatory`,
   láncela a mano y repita el paso 7 con la publicación nueva. Después active `watchdog`. Si había una corrección, compruebe que
   está en `data/boletin.json` → `corrections` y que `correctionsHeld` está vacío. Solo entonces ponga `send` en `true`: si el correo
   anda entre la vuelta atrás y la corrección, a quien se suscriba en ese rato le llega el boletín con el error, y quien recibe el
   resumen diario o semanal puede recibir la corrección de una edición que no le llegó (T26).

**El primer correo después de volver** cuenta los cambios desde la última edición que sigue valiendo y dice también qué departamentos están
ahora en naranja o rojo, o llegan a ese nivel en los próximos días, con su fecha. Puede repetir algo que la persona ya leyó. Sale con la
primera edición nueva: **si los datos arreglados son iguales a los de la publicación a la que volvió, no hay edición nueva ni correo** hasta
que cambie otra cosa, y entre dos ediciones han pasado hasta 26 horas. Si la edición retirada dio por cancelado un aviso rojo o naranja
que sigue, o dijo que bajó, escriba a mano, como dice [«Cuánto tarda»](#corregir-un-aviso-ya-mandado).

**Volver antes de arreglar también limpia el dato.** Cada corrida toma la publicación en línea como la anterior: si una fuente
no contesta, repite su último valor. Con la publicación equivocada en línea, repetiría el equivocado.

**Lo que no vuelve atrás:** los correos ya mandados, las suscripciones y las correcciones de lugar (D1), la rama `data-archive`,
las incidencias y los flujos de n8n.

**Ensayado el 25 de diciembre de 2026 en una computadora, sin tocar producción**, con dos publicaciones reales (la del 24 de
diciembre a las 22:29 de Lima, edición 87, y la del 23 a las 21:19, edición 81), cada una con las funciones de su commit,
servidas por turnos con `wrangler pages dev` y la misma base D1. `verify_live` reconoció cada una; la suscripción hecha con la
publicación nueva siguió activa con la anterior; las funciones unieron el histórico de noticias de cada día (28 683 y 29 279
líneas). Con el sitio en la edición 81, el boletín no mandó nada. En la edición siguiente, el flujo viejo le mandó el boletín
completo a todos, y el nuevo, solo los avisos posteriores a la 81: quien ya los había recibido los recibe otra vez, en un correo.
El ensayo no probó a quien se suscribió mientras lo equivocado estaba en línea, y las revisiones hallaron que esa persona se
quedaba sin el siguiente aviso rojo: desde entonces el flujo compara las ediciones por fecha, y lo cuidan las pruebas de
`n8n/test/boletin.test.mjs`.
**No se han ensayado los botones** de Cloudflare ni de GitHub: hacerlo cambia el sitio en línea y lo decide el propietario.

## Corregir un aviso ya mandado

El correo sale solo cuando el sitio muestra un aviso rojo o naranja nuevo. Si ese aviso estaba mal, arreglar el dato no se lo
dice a quien lo recibió: a la mañana siguiente le llega «baja de rojo a sin avisos», y quien pidió solo los importantes no
recibe nada. En la falsa alarma de Hawái de 2018 la corrección tardó 38 minutos porque nadie la tenía prevista
([informe de la FCC](https://docs.fcc.gov/public/attachments/DOC-350119A1.pdf)).

**Primero, mire la página de la institución.** Si ella cambió o canceló su aviso, no hay nada que corregir: el sitio lo dice solo
(«Cancelado», «baja»). Si el sitio mostró de menos, o dio por cancelado un aviso que seguía vigente, tampoco: al arreglar el
dato, el aviso sale como nuevo. La excepción es si el sitio volvió a una publicación anterior que ya lo mostraba bien
([el primer correo después de volver](#volver-a-una-publicación-anterior)).

1. **Pare el correo:** en n8n, `send` en `false` en el nodo **Configuración**, y guarde (en n8n 2.x, también publique). Así el
   error no sale otra vez en un resumen. Pero tampoco salen los avisos verdaderos: si una institución publica un naranja o un rojo
   nuevo antes de que la corrección esté lista, vuelva a ponerlo en `true`.
2. **Busque el aviso**, desde `python/`: `python -m tools.corregir_aviso --listar` muestra lo que dijeron las últimas ediciones, con la
   clave de cada aviso y el nivel que dimos en cada departamento. Si el sitio ya volvió a una publicación anterior, agregue
   `--boletin https://<id>.enso-peru.pages.dev/data/boletin.json`, con la dirección del despliegue equivocado.
3. **Escriba la corrección:** la clave y, por cada departamento equivocado, qué nivel da el aviso. Antes escriba
   `enlace=$(cat)`, pulse Intro, pegue la dirección de la página donde lo comprobó, y pulse Intro y Ctrl+D. (Muchas direcciones del
   SENAMHI llevan `&`: pegada dentro de la orden, la terminal la corta ahí y ejecuta el resto.)

   ```
   python -m tools.corregir_aviso CLAVE --dice 20=amarillo 24=ninguno --enlace "$enlace"
   ```

   Los niveles son `rojo`, `naranja`, `amarillo`, `ninguno` (el aviso no le daba nivel a ese departamento) y `sin-confirmar`. Son
   los que dice la institución, no lo que creemos. La herramienta muestra el correo tal como saldría. Si está bien, repita con
   `--escribir`: la agrega a `config/correcciones-boletin.json`.

   Dé solo los departamentos donde lo que dijimos estaba mal. El mismo aviso puede ser cierto en los demás, y el correo dice que en
   ellos no se encontró error. Si lo que publicamos no era un aviso, diga por qué: `--motivo cancelacion` o `--motivo simulacro`. Las
   frases son fijas, para que ninguna se lea como «ya no hay peligro».
4. **¿Aún no se sabe qué dice la institución?** No espere: `--dice 20=sin-confirmar`. El correo dice que el nivel está sin confirmar y
   que se trate como vigente, y sale sin arreglar el dato. No junte en la misma orden un departamento ya comprobado y otro en duda:
   la corrección entera esperaría al arreglo. Primero la duda, y después lo comprobado.
5. **¿Se supo algo más?** Repita la orden solo con lo nuevo. Hay una corrección por aviso: la siguiente trae los departamentos de la
   anterior y toma su lugar, y cada persona recibe solo lo que cambió. Si el nivel dudoso era el correcto, dé ese mismo nivel y el
   correo lo confirma.

   La herramienta avisa con «OJO» si después de la corrección anterior dijimos un nivel más alto: el correo dirá que ese nivel fue un
   error. Si el aviso sí lo tuvo y después bajó, repita la orden con `--decia 20=naranja`: el nivel que estuvo mal es ese, y del rojo no
   se dice nada. Sirve también la primera vez, cuando dijimos dos niveles y solo el más bajo estaba mal. Si el nivel que se puso en
   duda era cierto y el aviso bajó después, dé ese nivel (`--dice 20=rojo`): el correo lo confirma y dice cuál rige ahora. Si después hay
   que corregir uno más bajo, publique antes esa respuesta: con `--decia` la herramienta no deja reemplazar una que no ha salido.
6. **Arregle el dato en el mismo PR.** Mientras el boletín muestre más de lo que dice el aviso, la corrección espera
   (`correccion-sin-arreglo`): si no, el correo diría una cosa y el sitio otra. También espera si, antes de publicarse, el boletín dijo
   algo peor de esos departamentos (`correccion-vieja`): mire otra vez el aviso, repita la orden con `--escribir` y fusione. La nueva
   toma el lugar de la que no salió. Si la herramienta muestra «OJO: el sitio muestra ese aviso con menos nivel» o «ya no muestra ese
   aviso», y el aviso sigue vigente, arregle también eso.
   La de un aviso de ríos no espera si ese día nadie puede leer su lista. Arregle el dato igual, en el mismo PR: cuando la lista se vuelva a
   leer, el sitio diría otra vez el nivel equivocado. Si el sitio lo leyó otra vez después de la hora en que usted miró el aviso, el Boletín
   lo sigue contando como «sin confirmar», aunque la corrección ya haya salido: pudo volver a ser cierto.
   Lo fusiona el propietario.
7. **Compruebe la publicación:** en `data/boletin.json`, `corrections` tiene la corrección y `correctionsHeld` está vacío. La
   pestaña Boletín la muestra arriba.
8. **Ponga `send` en `true`.** En la hora siguiente, la ejecución de n8n dice «Corrección de un aviso ya mandado: N correos».

**Cuánto tarda:** la fusión, la publicación (de 45 a 85 minutos) y hasta una hora de n8n. Si el error no puede esperar eso,
mande a mano, desde la misma cuenta de Gmail, el texto que mostró la herramienta, y agregue al final: «Para dejar de recibir el
boletín, use el enlace «Darse de baja» de cualquier boletín anterior, o responda este correo». Los destinatarios van en copia
oculta: son `to` y `bcc` del nodo **Configuración** y las suscripciones activas, que se ven en la salida de «Leer suscripciones»
de la última ejecución. No copie esa lista fuera de n8n y de Gmail. La corrección se escribe igual, para que quede en el sitio y en
los resúmenes; quien ya recibió la suya a mano la recibirá otra vez.

La reciben una sola vez quienes recibieron una edición equivocada, con cualquier frecuencia; quien pidió solo los importantes, si el
error salió en un cambio importante. A veces le llega también a quien recibió correos de esas fechas, pero no la frase equivocada (T54).
En las ediciones guardadas, la frase equivocada pasa a decir lo de ahora, y ningún resumen
pendiente la anuncia. La corrección se publica 14 días.

**Lo que no cubre.** En los dos primeros casos, la única vía es el correo a mano, con un texto propio:

- **El estado de alerta del ENFEN** y los avisos que el sitio dio por cancelados: la herramienta corrige avisos nuevos, que
  suben o que empiezan.
- **Un nivel correcto en la fecha equivocada** (un rojo de mañana mostrado hoy). La corrección habla del nivel, no del día: diría que
  un rojo verdadero fue un error nuestro. Diga en el correo qué nivel es, desde cuándo rige y que no lo dé por pasado.
- **Un aviso mal ubicado que sí rige en otro departamento** que no nombramos. La corrección quita el lugar equivocado; el que faltaba
  sale solo, como aviso, al arreglar el dato.
- **Quien cambió su frecuencia** después del correo equivocado puede quedarse sin ella: el flujo guarda hasta qué edición mandó
  cada vía, no cada correo.
- **Una vuelta atrás con el correo andando.** Si no se paró el envío, alguien puede quedarse sin la corrección, o recibir la de
  una edición que no le llegó (T26).
- **Las ediciones anteriores a este cambio** no guardan el nivel de cada departamento. En un aviso que ya terminó, `--listar`
  muestra en todos el más alto: compruébelo antes con el correo que salió.

El flujo importado en n8n tiene que conocer las correcciones: si hay una incidencia `n8n-flow-old` del boletín, actualícelo antes
([n8n](n8n.md#cambios-y-actualizaciones)): se importa en el flujo que ya existe, con sus nodos borrados.

## Retirar una nota a pedido de una persona

El sitio publica titulares y resúmenes de prensa que nombran a personas. Quien aparece en una nota puede pedir que se
retire. Esta es una lectura de la [Ley 29733](https://www.gob.pe/institucion/congreso-de-la-republica/normas-legales/243470-29733)
y su [reglamento, DS 016-2024-JUS](https://cdn.www.gob.pe/uploads/document/file/7568330/6426760-decreto-supremo-n-016-2024-jus-reglamento-de-la-ley-n-29733-ley-de-proteccion-de-datos-personales-publicado-nov-2024.pdf),
hecha por una IA: **falta que la revise un abogado**, sobre todo antes de negar un pedido.

**Todo lo que diga de quién es la nota queda fuera del repositorio**: ni en un commit, ni en un PR, un issue, una prueba o
un mensaje del registro. Si alguien abre un issue público pidiendo un retiro, copie los datos al registro privado, borre
el issue y responda en privado.

**El registro privado.** Hay que poder probar que se respondió, y guardar con qué (art. 68.4 del reglamento). Es un documento que
solo ve quien atiende los pedidos, fuera del repositorio, en la misma cuenta de correo a la que llegan. De cada pedido guarda solo
esto: la fecha, el nombre y el correo de la persona, el enlace de la nota, la decisión con su motivo y la respuesta enviada. No
guarda copias de DNI. Cada pedido se borra a los dos años de respondido, salvo que haya un reclamo abierto; ese plazo es una
propuesta y también lo revisa el abogado.

**Qué se decide, en este orden:**

| Caso | Qué se hace |
|---|---|
| Menor de edad, víctima de violencia, datos de salud o domicilio | Se retira siempre, lo pida quien lo pida |
| Dato falso o viejo (caso archivado, absolución) | Se retira |
| Persona particular nombrada de paso | Se retira |
| Persona particular en un asunto que hoy es de interés público | Se pesa el tiempo, la exactitud, el daño y si hace falta el nombre. Aquí casi nunca hace falta |
| Funcionario o candidato, por su función | Se queda y se corrigen los errores. Se vuelve a ver cuando deja el cargo |
| Orden de un juez o de la autoridad de datos personales | Se cumple en su plazo |

**Plazos** (días hábiles): desde que llega el pedido, la nota deja de mostrarse mientras se revisa. La respuesta tiene un
máximo de 10 días (art. 69.3). Se amplía una sola vez, por otros 10 como máximo, y el motivo hay que decírselo a la persona dentro
de los primeros 10 (art. 71). La meta aquí es retirarla el primer día y responder en cinco.

**Identidad:** no pida el DNI de entrada. Basta el nombre como sale en la nota y que responda desde el mismo correo. Alguien puede
hacerse pasar por otra persona para esconder una nota (T29), pero un retiro equivocado se puede deshacer (abajo) y una carpeta con
copias de DNI es un riesgo nuevo.

**Pasos:**

1. La primera vez, cree la clave de la lista con `python -m tools.retirar_nota --clave-nueva`. Guárdela en su gestor de
   contraseñas y como secreto `RETIRADAS_CLAVE` del repositorio (Settings → Secrets and variables → Actions). Si se pierde,
   hay que rehacer la lista desde el registro privado.
2. Baje el histórico completo: `sources/news/items.jsonl.gz` de la rama `data-archive`.
3. Con la clave en la variable `RETIRADAS_CLAVE`, busque la nota desde `python/`:
   `enlace=$(cat)`, Intro, pegue el enlace, y pulse Intro y Ctrl+D; después,
   `python -m tools.retirar_nota "$enlace" --historico items.jsonl.gz`. (Un enlace o un titular pegado dentro de la orden puede traer
   comillas, `&` o `$`, y la terminal los ejecuta. Con `read` ejecuta la segunda línea, si lo pegado trae dos.) Muestra todas sus
   copias; la misma nota suele llegar también por Google Noticias. Si la persona no dio el enlace, `python -m tools.retirar_nota --buscar --historico
   items.jsonl.gz` pregunta el nombre y muestra las notas que lo dicen. Revise que todas sean la misma y repita con `--escribir`.
4. Haga un PR solo con `config/noticias-retiradas.json`, con el título «retirar una nota» y nada más. La lista guarda claves
   que no dicen qué nota es.
5. Tras la publicación, bájela y revísela con las órdenes del paso 2 de [Volver a una publicación
   anterior](#volver-a-una-publicación-anterior) y la dirección `https://enso-peru.pages.dev`: debe decir «0 reapariciones». La lista también quita la nota de la copia de `data-archive`, y no deja que vuelva desde el feed. La primera
   vez que la lista tiene notas, la corrida vacía además los archivos de cada día de esa rama (`sources/news/<día>.jsonl`): quitar
   solo la nota la mostraría entera en el commit, como la única línea borrada. No se pierde nada, porque el histórico completo ya
   trae las demás.
6. Si la nota estaba en Memoria de desastres, el catálogo se reconstruye con la clave puesta. No haga un PR solo para eso: su
   diferencia mostraría el registro retirado como lo único que cambió. Espere a la cosecha siguiente, que cambia muchos, o
   láncela (`memoria-cosecha`).
7. Busque el enlace y el titular en el repositorio y en todas sus ramas públicas, desde la raíz. Escriba otra vez `enlace=$(cat)` y
   pegue el enlace como en el paso 3 (si abrió otra terminal, o si buscó por nombre, está vacío), y luego `titular=$(cat)` y el titular,
   en una sola línea. Después:
   `git fetch origin && git grep -lF -e "$enlace" -e "$titular" $(git for-each-ref --format='%(refname)' refs/remotes/origin)`.
   Tarda unos minutos, y no ve lo que está comprimido. Anote en el registro privado en qué ramas sale: la respuesta lo dice. `data-n8n`
   la reescribe el recolector cada noche con lo que los medios publican, así que la nota sale de ahí cuando el medio deja de
   listarla. Las ramas `bot/fixtures/*` y `bot/news-probe/*` guardan copias de prueba: si la nota está en una que ya nadie usa, pida
   al propietario que la borre. Si aparece en los
   datos de prueba (`python/tests/fixtures/live-run/`, `python/tests/fixtures/news-probe/`,
   `python/tests/fixtures/sources/`, `python/tests/geo/gold-noticias.jsonl` y `holdout-noticias.jsonl`), cambie ahí el nombre
   por uno inventado, junto con otros cambios de esos archivos. Quien lee el historial todavía ve la versión anterior.
8. Borre los despliegues anteriores en Cloudflare Pages: cada uno conserva la publicación de su día en su propia dirección. Espere a
   que haya dos publicaciones buenas después del retiro: desde que los borre, solo se puede [volver](#volver-a-una-publicación-anterior)
   a esas.
   Si la nota tenía una corrección de lugar, borre su fila en la consola.
9. Responda a la persona y anote en el registro privado las fechas, la decisión y la respuesta enviada.

**Si el retiro fue un error**, quitar las claves no trae la nota de vuelta: ya salió de la copia. Revierta el commit de la lista,
saque la copia anterior del historial de `data-archive` y únala a la de hoy:

```
git fetch origin data-archive
git log --format='%h %cd' origin/data-archive -- sources/news/items.jsonl.gz    # elija el último de antes del retiro
git show <commit>:sources/news/items.jsonl.gz > antes.jsonl.gz
git worktree add -B data-archive ../copia origin/data-archive
python3 python/tools/merge_history.py antes.jsonl.gz ../copia/sources/news/items.jsonl.gz
git -C ../copia commit -am "archive: histórico de noticias" && git -C ../copia push origin data-archive
```

Hágalo con la lista ya revertida y `RETIRADAS_CLAVE` puesta: si no, el programa vuelve a quitar la nota o no hace nada. La corrida
siguiente la agrega al sitio (`news-history-restored`).

**Lo que no se puede borrar**, y hay que decírselo: el historial de git de `main`, de `data-archive` y de `data-n8n`, y las respuestas
crudas de los medios que guardan `data-archive` (`sources/news-*`) y, mientras el medio liste la nota, `data-n8n`. Son ramas
públicas, y la lista de retiradas no las filtra: quitarlas exige reescribir la rama, y eso lo decide el propietario. Tampoco las
copias que otros bajaron, los correos ya enviados, los buscadores y la nota del propio medio. Desde ahora `/data/news/*` y `/data/archive/*` llevan
`X-Robots-Tag: noindex`, para que los buscadores no las guarden.

**Dos cosas que esta lista nunca hace.** No retira un aviso oficial, aunque tenga el mismo titular. Y si la clave falta, no
detiene el sitio: esa corrida publica los avisos oficiales con sus correcciones de lugar, deja fuera todas las notas de prensa y
abre la incidencia `withdrawn-notes-unreadable`. La copia de `data-archive` no se toca, y el histórico vuelve entero cuando la
clave esté puesta. La cosecha de Memoria sí se detiene sin la clave: publicar un catálogo con la nota retirada sería peor.

**Texto para responder:**

> Retiramos la nota de nuestro sitio, de los archivos descargables y de la copia del histórico el [fecha], y evitamos que
> vuelva a entrar. Los archivos eran públicos y otras personas pudieron copiarlos. El proyecto en GitHub, que también es público,
> conserva versiones anteriores y copias de lo que publicaron los medios, donde la nota puede seguir [en: …]. No controlamos la nota del medio original ni los buscadores: puede pedírselo a [medio] y al buscador.
>
> Guardamos en un registro privado su nombre, su correo, el enlace de la nota y esta respuesta, para poder probar que
> atendimos su pedido. Está en [servicio y país] y lo borramos a los dos años.

Si no se retira, la respuesta dice el motivo concreto y que la persona puede reclamar ante la Dirección de Protección de Datos
Personales del Ministerio de Justicia y Derechos Humanos, o presentar un hábeas data. Lleva también el párrafo del registro privado:
de un pedido negado se guardan los mismos datos.

El correo al que se escribe un pedido todavía no está en el sitio: lo elige el propietario.
