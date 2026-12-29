# Boletín de eventos El Niño

Una hoja con lo que pasa hoy por El Niño en el Perú: arriba el país (mapa por nivel, cuántos departamentos hay en
cada nivel y qué se viene), abajo los diez departamentos más críticos con qué podría pasar, cuándo y quién lo dice.
Está en la pestaña **Boletín** (`#/boletin`), sale en cada actualización diaria y es la misma que llega por correo.

La revisión de noviembre de 2026 (seis problemas por sección, con su arreglo y las fuentes) está en
[boletin-revision.md](boletin-revision.md).

Código:

| Archivo | Qué hace |
| --- | --- |
| `python/enso/boletin.py` | Arma `data/boletin.json` desde lo que ya publica el sitio: el mapa de alertas (`feed.json`), el ENFEN (`dashboard.json`) y el escenario del CENEPRED. También el correo (`data/boletin-correo.html`), el texto para WhatsApp, dos CSV y el canal Atom de ediciones (`data/boletin.xml`) |
| `python/enso/observatory.py` | Lo llama al final de la publicación; si falla, la publicación sigue sin boletín (`boletin-exception`) |
| `public/assets/js/boletin.js` | La pestaña. No calcula nada: presenta el JSON |
| `python/enso/boletin_img.py` | La imagen para compartir (`data/boletin.png`, 1200 × 630: mosaico, contadores, ENFEN y qué cambió) y su página con Open Graph (`data/boletin-compartir.html`), sin dependencias |
| `functions/_lib/boletin-subs.js` (`/api/boletin/*`) | La suscripción por correo: doble confirmación, preferencias, baja en un clic y la lista que lee n8n |
| `n8n/lib/boletin.js`, `n8n/nodes/boletin*.js` | Cuándo y a quién se manda el correo (flujos «ENSO · Boletín de eventos El Niño por correo» y «ENSO · Boletín: correo de confirmación de la suscripción») |
| `python/tests/test_boletin.py`, `python/tests/js/boletin-subs.test.mjs`, `n8n/test/boletin.test.mjs`, `n8n/test/e2e-boletin.sh` | Pruebas, con la publicación real del 10 de noviembre de 2026 (`python/tests/fixtures/boletin/`) |

## Qué se muestra y de dónde sale

| Parte | Fuente | Regla |
| --- | --- | --- |
| Color de cada departamento | Los avisos vigentes o próximos del mapa de alertas (SENAMHI, INDECI/COEN, DHN, ANA, IGP) | El nivel más alto que la **institución** le dio a un aviso de un peligro de El Niño: lluvias, huaicos, inundaciones, oleaje, sequía o emergencia. No se inventa ningún nivel: un aviso sin nivel queda gris, «sin nivel» |
| Rojo | Nivel 3 de la institución | Peligro alto: actuar según las indicaciones de las autoridades |
| Naranja | Nivel 2 | Peligro: prepararse |
| Amarillo | Nivel 1 | Estar atento |
| Verde | Sin avisos de El Niño vigentes | Que no haya aviso no quiere decir que no haya riesgo |
| Rayado (o punteado en el correo) sin color de hoy | El aviso todavía no empieza | Se espera, aún no rige |
| Color de hoy con «luego …» (y «↑» en el mosaico del correo) | Un día siguiente del mismo aviso, u otro aviso próximo, trae un nivel más alto (`zonas.split_levels`, `boletin.later_text`) | El color es el nivel de hoy; «luego Rojo» dice a qué sube. Desde el 19-12-2026: antes se pintaba el más alto de todos los días y el departamento se veía rojo un día antes |
| Qué se viene | Estado del ENFEN y su comunicado | Las probabilidades salen **solo** de la tabla del informe técnico del ENFEN, con su página; si el informe está vencido o no se leyó, no se muestra ninguna |
| Riesgo de fondo | Escenario de riesgo por lluvias del CENEPRED | Distritos en riesgo muy alto y alto, sin cambios |
| Daños | Reportes del INDECI publicados en las últimas 72 horas | Se cuentan los de hechos ocurridos en esas horas (`fact: reciente`), con su enlace. Los de hechos anteriores, de peligro inminente o sin fecha legible van aparte (`fact`, `reportsOther`, `reportesOtros`) y no se dice que no haya pasado nada |

Un aviso del SENAMHI por zonas (nivel 2, 3 y 4 el mismo día, leído del GeoServer del SENAMHI) da a cada departamento
el nivel más alto que le toca en el mapa del día, no el nivel del aviso: la misma regla del mapa de alertas
([mapa-alertas](mapa-alertas.md#zonas-por-distrito-un-aviso-varios-niveles), `zonas.active_levels`).

**El nivel es del lugar y del día, en todas las partes del boletín.** `enso/plazos.py` parte cada aviso en tramos (desde,
hasta, nivel) por departamento. De esos tramos salen el color, la lista de avisos de cada departamento con el nivel que
cada uno tiene allí (`eventRanks`), «hasta cuándo» (el fin de **ese** nivel **allí**, no el del aviso) y los cuatro plazos
de «Cuándo». Si uno de los avisos que dan el nivel no dice cuándo termina, no se escribe ninguna fecha. Un aviso baja de
nivel cuando termina el día en que sus mapas lo tenían más alto; si la institución dice «rojo» y sus mapas no lo dan
ningún día, queda la palabra de la institución. Un aviso vigente cuyos días de mapa ya terminaron todos no da nivel a
ningún departamento (sale «sin nivel», no verde).

**Los momentos.** El SENAMHI cambia los niveles a las 00:00 y la actualización de la noche corre a las 23:37. La edición trae
hechos los cambios de las 72 horas siguientes (`moments`: niveles, contadores, plazos, frase, «qué se viene» y texto para
compartir, solo con lo que cambia) y la página usa el último que ya pasó (`alMomento`, `boletin.js`), también con la
pestaña abierta. El encabezado dice desde qué hora son los niveles. No se agrega nada que las fuentes no hayan dicho en el
corte. Un departamento cuyo último aviso vence sin que haya una edición nueva no pasa a verde: conserva lo último,
atenuado, y se cuenta aparte («los avisos ya vencieron: falta la próxima actualización»). Los correos no usan los
momentos: llevan los niveles del corte de su edición.

**Lo que no cabe se cuenta.** `boletin.json` trae todas las provincias de cada departamento y todos los reportes de daños
de las 72 horas que hay en `feed.json`. Ese archivo guarda todo lo vigente o próximo, los pronósticos de 24 horas que terminaron hace
menos de 25 y, en los lugares que queden hasta 60 (15 como mínimo), lo pasado más nuevo (`_fit`, `sourcefeed.py`). Tampoco se
recortan esos reportes de daños (`_counted`). Los lugares de un aviso van en la fila de su departamento, no en la de todos los
que toca. Cada salida recorta a su medida y dice cuántos faltan: la tabla, cuatro provincias «y 16 más»; la tarjeta
de un departamento, los avisos y reportes detrás de «Ver N más»; el correo, ocho cambios y «Y 4 cambios más en el
boletín»; la imagen, los cambios enteros que entran y la cuenta de los demás; la hoja impresa, los nombres de los
departamentos que quedaron fuera. Si falta uno solo y cabe, se nombra (`join_es`
y `corta`, que pasan los mismos casos de `python/tests/fixtures/listas.json`).

**Los textos.** Una frase que nombra un aviso con su nivel dice solo los departamentos que lo tienen, con el día en que
termina en cada uno (`where_when`): «Nuevo aviso rojo del SENAMHI: lluvias intensas en Cajamarca y La Libertad, hasta jue 24
dic, 23:59; en Lambayeque, hasta vie 25 dic, 23:59; en Piura y Tumbes, hasta sáb 26 dic, 23:59». Antes nombraba los tres
primeros departamentos del aviso por orden, que podían estar en amarillo, con el fin del aviso entero. Si la institución dice un
nivel y ninguno de sus mapas lo da, la frase lo aclara («en sus mapas, naranja»). A un boletín del COEN que no trae un nivel
propio lo pintan los mapas del SENAMHI, y se dice así («en los mapas del SENAMHI, rojo»).

Un aviso naranja o rojo sale al momento aunque lo traiga un solo canal, así que la línea de cada aviso nuevo, que sube o que
empieza dice por dónde se supo (`_through`): «del SENAMHI en Telegram», «del SENAMHI, difundido por el INDECI». La lectura rápida
del aviso más alto, también. Sin esa aclaración, un aviso del SENAMHI se leyó en su lista de avisos o en sus mapas. Si el nivel
salió de otro lado que el aviso, lo dice al final (`_level_from`): «Nuevo aviso rojo del SENAMHI en Telegram: lluvias intensas
en Tumbes (nivel según la lista del SENAMHI)». Va al final
porque esa línea suele ser el asunto del correo, que n8n corta a los 90 caracteres, y el peligro y el lugar importan más. El canal es el del feed que trajo la entrada, y el del nivel, el que anota su `basis`: no se compara lo que
dice cada canal ni se cuenta cuántos lo traen. Las líneas que no lo dicen, y por qué, están en [T18](rondas/2026-12-28-por-que-canal-se-supo.md).

El aviso que empieza se anuncia igual que uno nuevo, con su nivel y su lugar: «Empieza el aviso rojo del SENAMHI: lluvias intensas
en Arequipa, Moquegua y Tacna, hasta mar 29 dic, 23:59». Si su nivel más alto llega otro día, primero va el de ese día: «Empieza el aviso
del SENAMHI: lluvias intensas, el mar 10 nov naranja en Tumbes; rojo en Piura, desde mié 11 nov, 00:00» (`_starting_line`). Un cambio enlaza lo que
publicó la institución («Fuente oficial», `_official_link`) en la página, en los correos y en el canal Atom; en WhatsApp no, porque
la vista previa del mapa sale del único enlace del mensaje ([T156](rondas/2026-12-28-el-boletin-dice-donde-y-cuanto.md)). Van sin
enlace un departamento que baja, porque el aviso ya no está, y los avisos de ríos, quebradas y lluvias de 24 horas, cuya dirección
abre un archivo de datos.

**Un aviso sin un departamento legible.** El SENAMHI escribe a veces «la sierra», y sin sus mapas no se sabe qué departamentos son.
Ese aviso no está en ninguna fila ni pinta el mapa, así que el boletín lo nombra aparte (`unplaced_text`, `unplaced` en el JSON):
«Hay un aviso rojo del SENAMHI: lluvias intensas en departamentos que no se pudieron leer, hasta mié 11 nov, 23:59. Puede ser en el
suyo: lea «Lluvia intensa en la sierra»». Si sus mapas se leyeron y ya terminaron, dice «(los mapas no dicen dónde ni con qué nivel)». Va en la frase de resumen, en «Qué se viene», en la tabla vacía, en la ficha de un departamento sin avisos, en WhatsApp y, si es
naranja, rojo o de nivel desconocido, en el asunto del correo. Antes esos textos decían que no había avisos.

El fin de un nivel dice qué sigue
(«hasta jue 24 dic, 23:59; después, naranja»). Los contadores suman los avisos próximos,
así que dicen cuántos todavía no empiezan, y cuántos departamentos tienen avisos sin nivel. La frase de resumen y el texto
para compartir dicen además qué departamentos llegan a rojo en los
próximos días, y a naranja; el asunto del correo, si alguno llega a rojo (o a naranja, cuando hoy no hay ninguno). El asunto nombra
además los avisos de nivel desconocido, porque pueden ser rojos («un aviso de nivel desconocido en Tumbes», y no «sin avisos rojos ni
naranjas»): el que no se pudo leer, el que sigue pendiente, el que reúne varios niveles sin mapas y el de una fuente sin regla. No cuenta un
departamento que ya está en rojo, ni un aviso al que la institución no asigna nivel. De un nivel
que todavía no empieza se dice desde cuándo («llega a rojo desde sáb 26 dic, 00:00») y no «sube». Un departamento que hoy
baja y vuelve a subir en los próximos días no se anuncia como «baja», sino «Áncash: amarillo; llega a naranja desde lun 28 dic, 00:00».
El nivel de hoy termina donde empieza uno más alto, aunque el aviso que lo da siga. El texto para compartir trae, en un momento posterior al corte, desde qué hora son los niveles («Niveles desde el vie 25 dic, 00:00»); ese
texto no trae «Qué cambió», que cuenta lo del corte, y no se manda con la imagen, que también es la del corte.

Un mismo aviso del
SENAMHI difundido también por el INDECI cuenta una vez («también INDECI»), con los datos de la lista del SENAMHI; si solo uno de los dos trae los mapas, el nivel
es el de ese; si ninguno los trae y no dicen lo mismo, el más alto, con quién lo dijo. El mapa de alertas del sitio cuenta los
avisos de todos los peligros; el boletín, solo los de El Niño: por eso un departamento puede tener color en el sitio y
verde en el boletín (el pie del mapa de alertas lo aclara). Los avisos que no son de
El Niño (heladas, friaje, calor en la selva, volcanes) se cuentan aparte y no pintan el mapa.

### Orden de los departamentos

1. El nivel más alto de un aviso oficial vigente o próximo.
2. Si ese nivel rige ya o solo se espera.
3. Cuántos avisos tienen ese nivel.
4. Cuántos avisos relacionados con El Niño tiene en total.
5. Cuántas emergencias que reportó el INDECI ocurrieron en las 72 horas anteriores.
6. Qué parte de sus distritos el CENEPRED pone en riesgo muy alto.

El mismo orden está escrito al pie de la tabla y en el JSON (`order`).

### Tres formas (experimento A/B/C)

Cada visita ve una de tres formas, al azar y en partes iguales; quien elige una a mano la conserva. La analítica
anónima es la del mapa de alertas ([mapa-alertas](mapa-alertas.md)), experimento `boletin`: vistas, selecciones,
detalle y elección.

| Forma | Qué es |
| --- | --- |
| A · `mapa` | El mapa real del Perú, con la tabla de los diez debajo |
| B · `mosaico` | Un cuadrado por departamento (norte arriba, costa a la izquierda), que se lee igual en un celular y es el que va en el correo, porque Gmail no muestra SVG. Se recorre con las flechas |
| C · `ficha` | Ficha de impacto, armada con lo que hacen los mejores boletines (abajo): el estado del ENFEN en su escalera (No activo → Vigilancia → Alerta), «El boletín en 30 segundos», cuándo (hoy, próximas 24 h, 24 a 72 h, más adelante), qué hacer según el color y una tarjeta por departamento |

Las tres comparten: una frase de resumen arriba, contadores que filtran la tabla, la ficha del departamento elegido
(también con `#/boletin?dep=20`), los avisos vencidos atenuados, la nota de empate cuando hay más de diez en rojo y
«Qué hacer según el color» (orientación de INDECI y SENAMHI, nunca una alerta propia).

**De dónde sale la forma C.** El *ENSO Diagnostic Discussion* de la NOAA abre con el estado del sistema de alerta, una
sinopsis de una frase y la fecha de la próxima edición; la Met Office y la OMM (avisos basados en impactos) dicen,
por color, qué se espera y qué hacer; Meteoalarm junta los avisos oficiales sin crear niveles propios; el BoM de
Australia dejó de publicar en diciembre de 2024 su «dial» de vigilancia/alerta, porque un solo factor no explica el clima.
Por eso la escalera del ENFEN se presenta como su estado oficial y no como una probabilidad. Detalle y enlaces en
[boletin-revision.md](boletin-revision.md#investigación).

### Impresión

«Imprimir o PDF» deja una sola hoja A4 con los diez primeros en las tres formas (dos con los 25). Las pruebas de navegador
lo comprueban con el PDF de Chromium.

## Ediciones y reglas de aviso

Cada actualización diaria compara con el boletín anterior. Si nada cambió, la edición sigue igual («sin cambios
desde …»); si algo cambió, sale una edición nueva con la lista de cambios y la regla de cada uno. `recent` guarda las
últimas 14 ediciones con sus cambios.

Un pronóstico de 24 horas del SENAMHI (lluvia o quebradas) termina a las 12:00 y el siguiente puede salir horas después. En ese
rato el nivel de la página y del mapa baja, porque no rige ninguno, pero nadie ha dicho que el peligro bajó. El Boletín no lo cuenta
como una baja (`enso/pronosticos.py`). Compara la página con el último nivel que **dijo** de cada departamento:

- `state.told` guarda ese nivel donde es más que el de la página; `state.daily`, el último pronóstico de cada capa, con su fecha y el
  nivel que daba en cada departamento; y `state.waits`, en qué departamentos falta el siguiente; y `state.blind`, el
  último nivel leído donde el pronóstico más nuevo nombra un departamento sin nivel. Al terminar una edición, lo dicho es
  igual que la página, o falta un pronóstico que daba al menos eso. `segments[].told` lleva lo mismo a n8n, para que un correo que junta
  varias ediciones cuente el cambio desde lo que ya dijo.
- Al terminar, una línea (`pronostico-termina`) dice qué pronóstico era y que eso no quiere decir que el peligro bajó. No nombra
  niveles ni dice que falta el siguiente, porque el correo junta ediciones y copia sus cambios horas después.
- Lo que falta en la edición de ahora lo dicen el resumen, el asunto, la imagen y el texto para compartir (`counts.sinPronostico`, en
  cuántos departamentos daba más nivel, y `counts.pronosticoQueFalta`, cuál es), también en los `moments`.
- Cuando llega el nuevo: si trae el mismo nivel no hay nada que contar, y si trae menos, la baja se dice entonces, desde el último nivel
  dicho y con la razón («Junín baja de rojo a naranja. Hasta lun 28 dic, 12:00, el pronóstico de 24 horas del SENAMHI le daba rojo.»).
  La razón va también en `why`, y ese cambio no se junta con la línea de un aviso.
- Si otro aviso mueve la página sin pasar de lo último que se dijo, una línea sin `dep` (`pronostico-falta`) dice de qué nivel a cuál y
  por qué («Cusco pasó de sin avisos a naranja mientras faltaba el nuevo pronóstico de lluvia (edición de lun 28 dic, 15:00).»). Si pasa de lo último que se dijo, es
  una subida como las demás.
- Un pronóstico que llegó sin nivel que se pueda leer no cuenta como el siguiente, ni mientras rige ni cuando termina. Uno en verde, sí.
- El boletín del COEN que repite un pronóstico dura una hora más, así que se espera al siguiente 25 horas (`WAIT`). Después se deja de
  decir que falta, y no se inventa una baja: queda dicho lo que daba el otro pronóstico, si también falta.

| Situación | Regla | Qué se hace |
| --- | --- | --- |
| Un aviso oficial nuevo, rojo o naranja | `aviso-nuevo` | Correo inmediato |
| Un departamento sube a naranja o a rojo | `departamento-sube` | Correo inmediato |
| Un aviso sube a naranja o a rojo | `aviso-sube` | Correo inmediato |
| Un aviso naranja o rojo que se esperaba empieza a regir | `aviso-empieza` | Correo inmediato (amarillo o sin nivel: resumen) |
| El ENFEN cambia de estado | `enfen-estado` | Correo inmediato |
| Se cancela un aviso naranja o rojo ya comunicado | `aviso-cancelado` | Correo inmediato |
| Termina un pronóstico de 24 horas del SENAMHI y falta el siguiente | `pronostico-termina` | Va en el resumen diario, en una línea para todos los departamentos |
| Mientras falta, otro aviso mueve un departamento sin pasar del último nivel dicho | `pronostico-falta` | Correo inmediato si queda en naranja o rojo por otro aviso; si no, resumen |
| El SENAMHI reemplaza por otro un aviso ya comunicado | `aviso-reemplazado` | Va en el resumen diario; el aviso nuevo tiene su propia línea |
| Un aviso que se dio por cancelado o reemplazado vuelve a regir | `aviso-nuevo` («Vuelve a regir…») | Va en el resumen diario; si sube un departamento, correo inmediato |
| Avisos amarillos o sin nivel, departamentos que bajan, un comunicado del ENFEN sin cambio de estado, un escenario nuevo del CENEPRED, otro estado de la NOAA | `resumen` | Van en el resumen diario |
| El SENAMHI cambia entre sí el número de dos avisos, con las mismas fechas y niveles | — | Nada (`_renumbered`): ninguno subió |
| El mismo aviso difundido por dos instituciones, o una publicación sin cambios | `duplicado` | Nada |

## Correo con n8n y Gmail

El sitio lo publica todo; n8n solo lee `data/boletin.json` del sitio (no depende de que la fuente esté geobloqueada:
lo que solo responde desde el Perú ya llegó por el recolector del Perú) y decide:

- **Primera vez**: manda el boletín completo como «Primer boletín».
- **Algún cambio inmediato**: lo manda ya, con «[Aviso]» en el asunto.
- **Solo cambios de resumen**: espera a la hora del resumen (`digest_hour`, 7:00 en Lima) y manda uno al día con
  «[Resumen]».
- **Sin edición nueva**: nada.

Si la actualización diaria no pudo leer el boletín anterior, la numeración vuelve a la N° 1 (incidencia
`boletin-sin-anterior`); n8n reconoce esa serie nueva porque su fecha (`editionAt`) es posterior a la de la última
edición enviada, y la manda completa.

Compara con la última edición que **ese n8n** mandó y junta los cambios de todas las ediciones nuevas, así no se
pierde ninguno si salieron dos entre dos revisiones. Si el boletín publicado tiene más de 36 h, la ejecución falla
(lo ve el «Error workflow» de n8n): la actualización diaria no corrió.

El flujo es `n8n/dist/enso-n8n-boletin.json`: **Cada hora** → **Configuración** → **Leer boletín** → **¿Con lista?**
(→ **Leer suscripciones**) → **Decidir envío** → **¿Enviar?** → **Repartir correos** → **Enviar por Gmail** →
**Guardar estado**. Los punteros (la última edición enviada por cada vía) avanzan solo cuando Gmail contestó por
cada correo. Si Gmail manda unos y falla otros, **Guardar estado** anota los que salieron (bandeja de salida: cada
correo lleva un id de vía, suscripción y edición), la ejecución termina en error para que avise el «Error workflow»,
y la hora siguiente solo se reintentan los que faltan: nadie recibe dos veces el mismo correo. Un correo que falla
3 revisiones seguidas se da por perdido (queda en `dead`, con el motivo) y los punteros avanzan, para que una
dirección que Gmail no acepta no detenga a los demás. Cada resumen (el diario de los cambios menores, la vía diaria y
la semanal) se revisa una vez por período a su hora: si a esa hora no hay nada nuevo, el período queda revisado y lo
que llegue más tarde va en el resumen siguiente (no sale un «resumen» a las 15:00 ni el semanal un martes). El estado
de la máquina completa está en [maquinas-de-estado.md](maquinas-de-estado.md#20-envío-del-boletín-n8n).

Cada correo sale por el nodo Gmail de n8n (*Send a message*, sin la firma de n8n), con la credencial Gmail OAuth2
como cualquier nodo Gmail. Ese nodo no deja poner cabeceras propias, así que no lleva `List-Unsubscribe` (la baja en
un clic que Gmail y Yahoo exigen a quien manda más de 5000 correos al día): la baja es el enlace del pie de cada
correo. A cada suscriptor le llega su propio correo, con su enlace de baja y solo lo que pidió:

Una frecuencia que no está en la tabla (por ejemplo «mensual») se rechaza con 422 al suscribirse o al cambiar las
preferencias; antes se guardaba «todo», la más frecuente.

| Frecuencia | Qué recibe |
| --- | --- |
| `todo` | Lo mismo que la lista fija: lo importante, en la hora siguiente a cada actualización del sitio (normalmente dos o más al día; si una falla, tardan más), y el resumen diario |
| `importantes` | Solo los cambios importantes (naranja o rojo, estado del ENFEN), en la hora siguiente a cada actualización del sitio. Si el correo se atrasó y ese departamento ya bajó, también se lo dice |
| `diario` | Un solo correo al día, a la hora del resumen, con todo lo que cambió |
| `semanal` | Un solo correo a la semana, el lunes a la hora del resumen, con todo lo que cambió |

El flujo es uno solo y corre cada hora, pero solo manda cuando hay algo: una edición nueva con cambios para esa
suscripción, o una suscripción nueva. Las suscripciones `diario` y `semanal` tienen su propio puntero de edición
(`dailyEdition`, `weeklyEdition`) y en las demás revisiones no reciben nada. Si el lunes n8n estuvo apagado, el resumen
semanal sale en la primera revisión posterior a la hora del resumen de esa semana.

**Bienvenida.** Una suscripción que este flujo no conoce (la lista trae el `id` de cada una) recibe el boletín
completo en la revisión siguiente, a cualquier hora, con una línea que dice qué le llegará desde ahora. Después solo
recibe los cambios de ediciones posteriores a esa bienvenida. El flujo guarda en sus datos estáticos (`welcomed`) el
`id` de cada suscripción activa con la fecha de la edición de su bienvenida; las bajas salen solas de ahí. Es la fecha y no el
número porque, al [volver a una publicación anterior](operaciones.md#volver-a-una-publicación-anterior), los números se repiten.
Un estado de antes del 25 de diciembre de 2026 guarda el número, y el flujo lo convierte solo.

Si eligió departamentos, solo le llegan los cambios de esos (los del ENFEN le llegan siempre).

**Corrección.** Si un aviso ya mandado estaba mal, quienes recibieron una edición equivocada reciben una vez un correo aparte, con
cualquier frecuencia y a cualquier hora. Empieza por lo que rige ahora en sus lugares y sigue con una línea por departamento: qué
nivel dijimos y cuál daba el aviso, o que falta confirmarlo. A quien pidió solo los importantes le llega si el error salió en un
cambio importante. Hay una corrección por aviso; si después se sabe más, la siguiente toma su lugar y cada persona recibe solo lo
que cambió. En las ediciones guardadas, «baja de rojo a amarillo» pasa a decir el nivel del que bajó de verdad, y si no bajó, deja de
salir: cada baja guarda qué nivel daba cada aviso antes de ella (`was`). La escribe una persona y la fusiona el propietario; los pasos están en
[operaciones.md](operaciones.md#corregir-un-aviso-ya-mandado).

### Qué lleva cada correo (sin repetir)

Quien recibe varios correos al día no debe leer cinco veces lo mismo. Por eso:

| Correo | Lleva | No lleva |
| --- | --- | --- |
| Primero, bienvenida de una suscripción nueva (o serie reiniciada) | El boletín completo | — |
| Aviso, resumen, resumen diario y semanal | «Qué cambió desde el último correo», la frase y los contadores de ahora, el botón al boletín completo; el recuadro del ENFEN solo si el ENFEN cambió | El mosaico, «Qué se viene», «Qué hacer según el color» y los diez más críticos (iguales a los del correo anterior y a un clic) |

- **Cambios netos.** Entre dos correos se dice el cambio neto: un departamento que subió y volvió a su nivel, un aviso
  que salió y se canceló, o el ENFEN que cambió y volvió, no se cuentan; de dos comunicados seguidos queda el último;
  con un cambio de estado del ENFEN no se repite su comunicado (`consolidate` en `n8n/lib/boletin.js`). El nivel de un departamento se
  dice como está en el boletín que se manda, no como quedó en una edición ya pasada. A quien se suscribió en medio se le cuenta desde su
  bienvenida, y a quien ya recibió una edición en una revisión que no terminó, desde esa. Un aviso que terminó y volvió a regir sale como
  «Vuelve a regir el aviso…», y como «Nuevo aviso…» para quien no supo del primero.
- **Después de [volver a una publicación anterior](operaciones.md#volver-a-una-publicación-anterior)**, el primer correo de cada vía dice
  también los niveles de ahora y los que vienen («Niveles de ahora: naranja en Áncash. Piura: amarillo; llega a rojo desde mié 11 nov,
  00:00»): lo último que leyó cada persona pudo ser de la publicación que se retiró. Sale con la primera edición nueva: si nada cambia, no
  hay correo.
- **Una línea por aviso.** Un aviso nuevo para quince departamentos era una línea del aviso y quince de «sube a
  naranja»; ahora es una: «Nuevo aviso naranja del SENAMHI: … (suben a naranja: Piura, Tumbes y …)» (`fold_departments`
  en `python/enso/boletin.py`). Solo si ese aviso le da ese nivel a ese departamento: si se lo da otro, va en su propia línea. Igual con
  un aviso cancelado o reemplazado y los departamentos que bajan; si ese correo sale tarde, el flujo pone el nivel que tienen ahora y a
  cuál vuelven a subir (`endLine`).
- **El asunto dice el cambio**, no el estado de siempre: «[Aviso] Nuevo aviso rojo del SENAMHI: … (+1 cambio) ·
  Boletín El Niño N° 6». «Importante» solo marca cuando el correo mezcla cambios importantes y menores.
- **Sin repetir dentro del correo.** «Qué se viene» ya no repite el estado del ENFEN, el comunicado y las
  probabilidades (están en su recuadro) ni los conteos por nivel (están en la frase y los contadores): cada línea
  tiene su versión corta (`brief`), que usan también las formas A y B de la página.

Un correo de cambios pesa unos 14 KB, contra 41 KB del completo.

### Paso de configuración (lo hace el propietario o el colega de n8n)

Viene con `send = false`: hasta que se cambie, arma el correo y no lo manda (simulacro). Para ponerlo en marcha:

1. En n8n, **Credentials → Add credential → Gmail OAuth2 API** con la cuenta de Gmail que va a mandar los correos.
   Nombre: `Gmail boletín ENSO`. En n8n Cloud basta con «Sign in with Google»; en un n8n propio hay que crear el
   cliente OAuth en Google Cloud con la API de Gmail activa ([guía de n8n](https://docs.n8n.io/integrations/builtin/credentials/google/oauth-single-service/)).
2. Importar `n8n/dist/enso-n8n-boletin.json` y, en **Enviar por Gmail**, elegir esa credencial. (Con
   `N8N_GMAIL_CRED_ID=<id> node n8n/build.mjs` el flujo ya la trae elegida.)
3. En **Configuración**:
   - `to`: las direcciones que reciben, separadas por comas.
   - `bcc`: copias ocultas (para una lista más larga sin mostrar las direcciones).
   - `use_list`: `true` para mandar también a las suscripciones confirmadas del sitio (ver abajo); `list_url` solo si
     la lista no está en `<site>/api/boletin/lista`.
   - `sender_name` (el nombre del remitente; la dirección es la de la cuenta de Gmail), `digest_hour` (hora de Lima del resumen) y `site` si el sitio cambia de dirección.
4. Probar con **Ejecutar a mano** y `send = false`: la salida de **Decidir envío** muestra el asunto, a quién iría
   y el HTML. Con `send = true` y solo la propia dirección en `to`, llega un correo de prueba.
5. Poner `send = true` y activar el flujo (n8n 1.x) o publicarlo (n8n 2.x).

n8n guarda la última edición enviada solo en las ejecuciones del disparador (no en las manuales): por eso, las
pruebas a mano siempre se comportan como «primer boletín», y la primera hora con el flujo activo manda el boletín
completo una vez.

Gmail permite unos 500 destinatarios por día en una cuenta gratuita y unos 2000 en Google Workspace; para una lista
mayor conviene un grupo de Google como único destinatario.

Prueba con n8n real (sin Gmail de verdad: la credencial es falsa y se comprueba que el correo llega al nodo y que el
estado no se guarda si Gmail falla): `n8n/test/e2e-boletin.sh n8nio/n8n:2.44.4 /tmp/bol`. Corre en `n8n.yml`.

## Suscripción por correo

Cualquiera puede suscribirse desde la pestaña (**Recibir por correo**): pone su correo, elige frecuencia y,
si quiere, departamentos, y acepta el aviso de privacidad. Nada se activa hasta que pulsa **Confirmar** en el correo
que le llega (doble confirmación). Cada correo trae **Cambiar preferencias** y **Darse de baja**; la baja borra la
fila al momento, igual que «Borrar mis datos» en la página de preferencias. Un enlace dañado, ya usado o de una
suscripción anterior dice que no tiene nada que borrar y manda a usar el del último correo.

| Riesgo | Qué lo evita |
| --- | --- |
| Suscribir a otro | Doble confirmación; una dirección recibe como máximo 3 correos de confirmación por día |
| Averiguar quién está suscrito | La respuesta es la misma para una dirección nueva y una ya suscrita (a esta le llega «ya está suscrito» con su enlace de preferencias) |
| Programas que llenan formularios | Campo trampa invisible, tiempo mínimo de llenado, 5 pedidos al día por conexión (en IPv6, el /64 de la casa o el celular) y 20 por red (/24 o /48; el mensaje dice que la red se comparte y ofrece el canal Atom), y un tope de 200 correos al día. La segunda mitad de ese tope es solo para el primer correo de cada conexión: aunque unas pocas pidan muchos, quien llega después todavía puede suscribirse. Al llegar al tope, la función lo anota en su registro |
| Usar el flujo de confirmación para mandar otra cosa | El sitio pide el correo por su tipo (`confirmar`, `activa`, `prueba`) y la clave del enlace; el asunto, el texto y la dirección del enlace están escritos en el flujo (`functions/_lib/correo-corto.js`, el mismo archivo para el sitio y para n8n). El flujo tiene además su propio tope de unos 250 al día (`max_dia`), porque Gmail deja mandar unos 500 y con ellos salen los avisos. Es aproximado: n8n guarda la cuenta al terminar cada corrida, y varias a la vez pueden pasarse un poco. Si se sube `BOLETIN_DAILY_CAP` del sitio por encima de 250, hay que subir también `max_dia` (T106 en [TRADEOFFS.md](TRADEOFFS.md)) |
| Enlaces falsificados | Cada enlace lleva una firma (HMAC) con su uso (confirmar, baja, preferencias); uno alterado o de otro uso no sirve. El de preferencias, además de cambiarlas, puede borrar esa misma suscripción desde la página (T100 en [TRADEOFFS.md](TRADEOFFS.md)) |
| Pedidos desde otra web | Confirmar y cambiar preferencias exigen el mismo origen; la baja en un clic no (así funciona en Gmail) |
| Datos personales (Ley 29733 y su reglamento, DS 016-2024-JUS) | Se guarda el correo, las preferencias, el texto que se aceptó con su versión (`v2` desde el 25 de diciembre de 2026: la v1 iba junto a un aviso que decía que el correo no se compartía), las fechas y cuántos correos de confirmación se mandaron, en la base D1 de Cloudflare; se usan solo para el boletín. **Salen de esa base al mandar un correo:** pasan por el n8n de un colaborador (AWS, Estados Unidos) y por Gmail; el correo enviado queda en esa cuenta de Gmail y en el registro de ejecuciones de n8n hasta que se poda, también después de la baja. El sitio lo dice en «Sus datos» (junto al formulario), y nombra también a Resend si `/api/boletin/estado` dice que es la vía que se usa; una prueba compara ese texto con las tablas y los nodos de verdad; las pendientes se borran a los 7 días (al suscribirse alguien y cada vez que n8n lee la lista, cada hora; un enlace de confirmación vencido ya no confirma aunque la fila siga); pedir de nuevo el correo renueva el plazo; el aviso de privacidad está junto al formulario |

### Puesta en marcha (una vez)

1. En Cloudflare (*Workers & Pages → el proyecto → Settings → Variables and Secrets*), crear los secretos
   `BOLETIN_SECRET` (32 caracteres al azar o más: `openssl rand -base64 36`) y `BOLETIN_LIST_TOKEN` (24 o más). La
   base `GEO_DB` ya está vinculada. Ver [despliegue-cloudflare.md](despliegue-cloudflare.md).
2. Para el correo de confirmación, una de dos:
   - **Con n8n y la misma cuenta de Gmail (recomendado, sin costo):** importar
     `n8n/dist/enso-n8n-boletin-confirmar.json`; crear una credencial **Header Auth** llamada
     `Boletín: secreto del sitio` con nombre `X-Enso-Secret` y un valor al azar; elegirla en **Pedido del sitio** y la
     de Gmail en **Enviar por Gmail**; activar el flujo. Si el sitio tiene otra dirección, cambiar `site` en
     **Configuración** o construir los flujos con `N8N_SITE_URL=https://<dirección>/ node n8n/build.mjs`. En Cloudflare: `BOLETIN_MAIL_WEBHOOK` = la *Production URL*
     del disparador y `BOLETIN_MAIL_WEBHOOK_SECRET` = el mismo valor.
   - **Con Resend:** `RESEND_API_KEY` y `BOLETIN_FROM` (una dirección de un dominio verificado en Resend).
3. En el flujo del boletín: crear una credencial **Header Auth** `Lista del boletín ENSO` con nombre `Authorization`
   y valor `Bearer <BOLETIN_LIST_TOKEN>`, elegirla en **Leer suscripciones** y poner `use_list = true`.
4. Volver a publicar el sitio. La pestaña pregunta a `/api/boletin/estado` y el formulario depende de la respuesta:

| Respuesta | Formulario | Se vuelve a preguntar |
| --- | --- | --- |
| `enabled: true` | Abierto | No |
| `enabled: false` (falta algo en este despliegue) | Cerrado: «La suscripción por correo está apagada por ahora», con el canal Atom y WhatsApp | No |
| Una copia del sitio sin backend (por ejemplo, GitHub Pages): no se pregunta | Cerrado: «La suscripción funciona en el sitio publicado», con el canal Atom y WhatsApp | No |
| Sin respuesta en 20 segundos, un error o una página que no es del servicio, también con 404 (el sitio publicado la da si Cloudflare no atiende la API) | Abierto, y dice que el servicio no contestó: «Suscribirme» es el nuevo intento y lo escrito no se borra | Al volver a entrar a la pestaña |

La hoja del Boletín no espera esa respuesta. Mientras no se sabe por dónde sale el correo de confirmación, «Sus datos» dice
que puede ser Resend. Los enlaces del correo siguen la misma regla: solo el servicio puede decir que algo se hizo o que no
hay suscripción. Si no contesta, la página lo dice y deja intentar otra vez, también cuando no cargan las preferencias. El
panel del enlace no espera los datos del Boletín: quien viene a darse de baja puede hacerlo aunque la hoja no cargue.

### «No se pudo mandar el correo de confirmación»

El sitio pidió el correo y la vía de envío no respondió bien. El motivo queda en el registro de la función
(Cloudflare: *Workers & Pages → enso-peru → Functions → Real-time logs*, o *Deployments → el último → Functions*), en
una línea que empieza con `boletin:`:

| Lo que dice | Qué hacer |
| --- | --- |
| Diagnóstico: «falta BOLETIN_MAIL_WEBHOOK_SECRET» o «no empieza con https://» | Son dos secretos distintos, los dos en el entorno **Producción**: `BOLETIN_MAIL_WEBHOOK` es la **dirección** del flujo (`https://…/webhook/enso-boletin-confirmar`) y `BOLETIN_MAIL_WEBHOOK_SECRET` es la **clave**, igual al valor de la credencial «Boletín: secreto del sitio» de n8n (sin «Bearer»). Volver a desplegar después de cambiarlos |
| El panel de Cloudflare muestra el secreto pero el sitio dice que falta | Cada despliegue escribe en el registro de GitHub Actions (paso *Make sure the Cloudflare Pages project exists*) un aviso «Boletín» con lo que falta en **Production** según la API de Cloudflare (o si solo está en Preview), y el paso *Check the newsletter subscription is on* avisa si quedó apagada. Alternativa al panel: crear los secretos `BOLETIN_SECRET`, `BOLETIN_LIST_TOKEN`, `BOLETIN_MAIL_WEBHOOK` y `BOLETIN_MAIL_WEBHOOK_SECRET` como secretos del repositorio en GitHub (Settings → Secrets and variables → Actions): el despliegue los copia a Production de Cloudflare (sin espacios de más) antes de subir el sitio |
| `HTTP 404` | El flujo «correo de confirmación» de n8n no está publicado (activo). Publicarlo. Revisar que `BOLETIN_MAIL_WEBHOOK` termine en `/webhook/enso-boletin-confirmar` |
| `webhook-test` | `BOLETIN_MAIL_WEBHOOK` tiene la *Test URL*: cambiarla por la *Production URL* y volver a desplegar |
| `HTTP 403` con una página HTML («403 Forbidden», de nginx) | Un servidor delante de n8n corta el pedido antes de que llegue a n8n (reglas contra robots, por país o por IP). Por eso cada pedido lleva `User-Agent: EnsoPeru-Boletin/1`: un fetch de Cloudflare no lo manda y ese nginx corta los pedidos sin él. Ese mismo cortafuegos corta los cuerpos con HTML (`<!doctype>`, `<meta>`, `<style>`), y los de más de 8 KB, así que el asunto y el HTML que todavía necesita un flujo importado antes del 25 de diciembre de 2026 van en base64 (`subject_b64`, `html_b64`). El flujo actual no los usa: escribe el correo con `tipo` y `clave` |
| `HTTP 500` y en la ejecución de n8n «tipo o clave ausentes» | El flujo de n8n es más nuevo que el sitio publicado. Publicar el sitio (Actions → `observatory`). El orden al actualizar es: primero el sitio, después importar `enso-n8n-boletin-confirmar.json` en el flujo que ya existe, con sus nodos borrados antes |
| `HTTP 401` o `403` («Authorization data is wrong!», de n8n) | El valor de `BOLETIN_MAIL_WEBHOOK_SECRET` no es el de la credencial `X-Enso-Secret` del disparador |
| «Leer suscripciones» (n8n) da `HTTP 401: No autorizado.` | El nodo no usa la credencial «Lista del boletín ENSO», o su valor no es `Bearer ` + `BOLETIN_LIST_TOKEN` (exacto, sin espacios ni saltos de línea de más). «Boletín: secreto del sitio» va solo en «Pedido del sitio» del flujo de confirmación |
| `HTTP 503`: «La suscripción está apagada en este despliegue: falta …» (en «Leer suscripciones» o en el diagnóstico) | Falta o es corto el secreto que nombra, en el entorno **Producción** de Cloudflare. Un secreto nuevo o cambiado vale desde el despliegue siguiente: volver a desplegar (Actions → workflow principal → *Run workflow* en `main`). La página `/api/boletin/estado` responde `"enabled": false` mientras tanto |
| `HTTP 500` | El flujo corrió y falló: ver la ejecución en n8n (casi siempre la credencial de Gmail en **Enviar por Gmail**) |
| Sin `HTTP` | La dirección no responde: n8n no es accesible desde internet o la URL está mal escrita |

Cambiar un secreto en Cloudflare pide volver a desplegar (correr el flujo `observatory` a mano).

### Diagnóstico (`#/boletin?diagnostico`)

Abrir `https://enso-peru.pages.dev/#/boletin?diagnostico`, poner como clave el valor de `BOLETIN_LIST_TOKEN` y pulsar
**Probar** (`POST /api/boletin/diagnostico`). Muestra, sin mostrar ningún valor:

- el largo y la huella (SHA-256, 12 caracteres) de cada secreto de Cloudflare, y avisa si tiene espacios, saltos de
  línea o comillas de más o si es más corto de lo debido;
- la huella de `Bearer <BOLETIN_LIST_TOKEN>`, que debe ser igual a la del valor de la credencial «Lista del boletín
  ENSO» en n8n;
- qué contesta el webhook de n8n sin secreto, con uno falso y con el de Cloudflare, y qué quiere decir (sin publicar,
  secreto distinto, disparador sin credencial o todo bien);
- con una dirección en «Mandar un correo de prueba», un correo de verdad por la misma vía que la confirmación.

Para sacar la huella de un valor de n8n: `printf %s 'VALOR' | shasum -a 256 | cut -c1-12`.

**«Node … does not have access to the credential» en n8n.** El flujo importado trae el *id* de la credencial con que se
armó, que en otro n8n no existe, aunque el nodo muestre el mismo nombre. En cada nodo con credencial (**Enviar por
Gmail**, **Leer suscripciones**, **Pedido del sitio**) hay que abrir el desplegable y elegirla de nuevo (si ya parece
elegida, elegir otra y volver a la buena), guardar y publicar. Con `N8N_GMAIL_CRED_ID`, `N8N_LIST_CRED_ID` y
`N8N_BOL_HOOK_CRED_ID` al correr `node n8n/build.mjs`, el flujo sale con los *id* de ese n8n.

## Correo: formato y pruebas

El correo es una sola columna fluida de hasta 600 px (tabla para Outlook de escritorio), sin CSS que Gmail quite
(nada de grid, flex ni degradados), con modo oscuro (`color-scheme`), un texto previo para la bandeja, un resumen
de una frase arriba, una tarjeta por departamento en vez de una tabla ancha y el pie con el enlace de baja. Pesa muy
por debajo de los 102 KB a partir de los cuales Gmail lo corta. Las pruebas (`python/tests/test_boletin.py` y
`test_browser.py`) lo
revisan a 320, 375, 414, 600 y 1024 px de ancho, en claro y oscuro, y sin la hoja de estilos (como lo muestran
algunos clientes), sin desborde horizontal; también el contraste (AA) de los colores.

## Imagen para compartir y vista previa

Cada edición publica `data/boletin.png` (1200 × 630): el mosaico del Perú con el color de cada departamento, los
contadores, el estado del ENFEN, los más críticos y, si hubo, qué cambió. Se dibuja en Python sin dependencias.

- **WhatsApp, Telegram, Slack, Teams, Facebook:** el texto para WhatsApp termina con
  `data/boletin-compartir.html?n=<edición>`, una página con etiquetas Open Graph: al pegar el enlace, la aplicación
  muestra la imagen del mapa como vista previa, y quien lo abre va a `#/boletin`. El número de edición evita que
  WhatsApp muestre la imagen de una edición vieja (la guarda por dirección).
- **«Compartir» en el teléfono** manda la imagen junto con el texto (Web Share con archivos); donde no se puede,
  manda el texto y el enlace.
- **«Más → Imagen para compartir (PNG)»** la descarga, para un estado de WhatsApp, una presentación o un grupo.

## Canal Atom

`data/boletin.xml` lista las últimas ediciones con sus cambios, para lectores de noticias, Slack, Teams o cualquier
automatización; la edición actual lleva la imagen del mapa. Se anuncia en la página (`<link rel="alternate">`).

## WhatsApp

**Elegido: compartir a mano, gratis.** La pestaña tiene «Compartir por WhatsApp» (un enlace `wa.me` con el resumen
ya escrito, que abre WhatsApp para elegir el chat o el grupo) y «Copiar resumen». El texto es `whatsapp` del JSON:
primero «Qué cambió» (hasta tres cambios), después el estado de ahora (ENFEN, conteos y hasta cinco departamentos) y
el enlace que muestra el mapa como vista previa.

**Fase 2, automática: no es gratis.** Mandar mensajes sin que alguien los pulse exige la API de WhatsApp Business
(Cloud API de Meta): un número dedicado, verificación de la empresa, plantillas aprobadas y, desde el 1 de julio de
2025, pago por cada mensaje de plantilla entregado; una alerta a quien no escribió en las últimas 24 h es una
plantilla de «utilidad» y se cobra ([precios de Meta](https://developers.facebook.com/docs/whatsapp/pricing/)).
n8n tiene el nodo «WhatsApp Business Cloud» para cuando se decida: se agregaría a este mismo flujo detrás de
**¿Enviar?**, con el mismo texto. Las vías no oficiales (bots con WhatsApp Web) incumplen las condiciones de WhatsApp
y pueden bloquear el número, así que no se usan.

### Tope atómico de intentos de confirmación

El cupo por dirección se reserva con un UPDATE condicional antes de llamar a Gmail/n8n. Tres intentos por día (UTC) como máximo por fila, incluso si llegan ocho solicitudes al mismo tiempo. Una respuesta ambigua o el agotamiento del cupo global consume la reserva: no se devuelve porque el proveedor podría haber aceptado el correo. El día nuevo vuelve a habilitar los intentos; una petición atrasada no reinicia el contador nuevo. El UPSERT de una suscripción solo cambia preferencias mientras esté pendiente; la confirmación concurrente no permite escribir preferencias sin autorización. No es una garantía de entrega exactamente una vez; la reconciliación de envíos queda fuera de este cambio.
