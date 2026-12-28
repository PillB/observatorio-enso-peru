# Tablero: datos externos

`python -m enso.tablero.externo` arma cada hora el documento `tablero-externo/1` ([contrato](contrato/externo.schema.json)):
lo que dicen hoy las instituciones, para la mitad izquierda de la pantalla «Cómo amaneció». `tablero.yml` lo comprueba y lo
envía a `/api/tablero/ingesta/externo`.

```
cd python
python -m enso.tablero.externo --out /tmp/externo.json --estado /tmp/estado.json --modo demo
python ../docs/tablero/contrato/validar.py externo /tmp/externo.json
```

Salidas: 0, publicó; 1, ninguna fuente respondió (el documento se escribe y lo dice); 2, no pudo correr.

## Reglas

- **Un hueco no es un cero.** Si una fuente no responde o cambió, sus indicadores quedan `sin_dato` con el motivo. Las
  demás no cambian.
- **Un nivel fuera de su escala no se adivina.** Hay una sola tabla de traducción (`ext_base.RANGOS`): el SENAMHI publica
  tres escalas con números parecidos (avisos 1 a 4, SONICS 1 a 3, estaciones −1 a 3).
- **Un bloqueo es un «no».** Un 403 o una página de verificación no se rodea: la fuente pasa a registro manual.
- **De 1 a 4 personas no se da el número.**
- **El color de hoy sale del mapa de hoy.** El de mañana no lo cambia hasta las 00:00 de Lima.

## Fuentes

| Fuente (`id`) | Clase | Vence a las | De dónde sale |
|---|---|---|---|
| `senamhi-avisos` | aviso | 3 h | GeoServer, capa `g_aviso:view_aviso`, por número y día |
| `senamhi-umbrales` | observado | 2 h | GeoServer, `g_umbrales:umbrales_precipitacion` |
| `senamhi-rios` | observado | según el ritmo de cada estación | GeoServer, estaciones hidrológicas |
| `senamhi-embalses` | observado | 7 días | GeoServer, `g_dbphisis:reservorios` |
| `senamhi-quebradas`, `senamhi-expuestos-*` | aviso | 38 h desde las 00:00 de su fecha | GeoServer, grupo `g_acti_quebrada` |
| `senamhi-sonics-vias` | modelo | al terminar el día | GeoServer, SONICS vial: la capa cuyo día es hoy, según `SONICS-PRONOSTICO-0k` |
| `mtc-vias` | reporte | 36 h desde las 00:00 de su fecha | `vias_mtc.csv` de la rama `data-vias-mtc`, con los reportes de la mañana y de la noche; si falta, no sirve, no es del último reporte de `vias_mtc_reportes.csv` (cuando esa lista exista), no cuadra con el resumen del MTC o es más vieja, el libro de Excel que el centro de emergencias del MTC sube cada mañana a gob.pe. El de la noche cuenta desde las 12:00 |
| `minem-emergencias`, `minem-emergencia` | reporte | 36 h; cada una, hasta que otra norma la termine o venza su plazo | Normas del MINEM en la búsqueda de gob.pe (RSS) |
| `contraloria-medicinas`, `contraloria-faltantes` | reporte | 36 h; las notas, 30 días | Notas de la Contraloría en la misma búsqueda |
| `inei-precios` | reporte | 36 días | Informe mensual de precios del INEI, en PDF: alza anual en 26 ciudades |
| `sunass-cortes` | reporte | 24 h sin un corte nuevo | Buscador público del registro de interrupciones de la SUNASS |
| `sunass-detalle` | reporte | mientras el corte siga en curso | Del mismo registro: un hecho por corte, con tipo de interrupción, servicio afectado, motivo y reposición prevista. El distrito, las conexiones y la dirección salen de `cortes_sunass.csv`, en la rama `data-cortes-agua`. Las horas seguidas se cuentan con los tramos de esa tabla y las horas de inicio y retorno que el registro da en cada lectura. Si el corte de la tabla anotado más tarde tiene más de 36 horas, se perdió una lectura: no se publican los anunciados y el robot avisa |
| `osinergmin-luz`, `osinergmin-cortes` | reporte | 24 h sin un corte nuevo; cada uno, 72 h | `cortes_luz.csv` de la rama `data-cortes-luz`, que escribe el flujo `n8n/cortes-luz` (PR 319). Mientras esa rama no exista, sale «sin dato» |
| `mtc-tramos` | reporte | mientras el tramo siga afectado | Del mismo libro: un hecho por vía nacional cerrada (`tramo`), con paso limitado (`via-limitada`) o restringida sin más detalle (`via-demora`, solo las de los últimos 7 días). De las dos primeras, también el tramo y la ruta alterna que escribe. Si el reporte se atrasa, la lista sigue hasta 72 h con su fecha |
| `defensoria-notas`, `defensoria-protestas` | reporte | 96 h sin una nota nueva | Notas diarias de la Defensoría, por la API pública de su WordPress |
| `midagri-mercado` | reporte | 6 días | Boletín en PDF de cada día hábil, en la página del mes de gob.pe |
| `cdc-diarreas`, `cdc-respiratorias` | reporte | 21 días | Boletines semanales en PDF que enlaza la página de vigilancia del CDC |
| `cdc-leptospirosis` | reporte | 21 días | El mismo tipo de boletín, que baja `tablero-lento.yml` una vez al día |
| `cdc-dengue` | reporte | 13 días | Sala situacional del CDC |
| `defensoria-conflictos` | reporte | 62 días | Reporte mensual, página HTML |
| `enfen` | reporte | 20 días, o dos días después del comunicado anunciado | Copia publicada por este observatorio |
| `titulares` | reporte | 30 h | Noticias agrupadas por este observatorio |
| `indeci-impacto`, `susalud-camas` | manual | 24 h | Se anotan a mano en la consola |

La consola de datos internos toma la lista de fuentes manuales del propio documento (clase `manual`, con producto y
enlace): no hay otra copia que mantener.

## Rutas comparadas

Medido el 24 de diciembre de 2026 desde un servidor fuera del Perú. Falta repetirlo otros dos días.

| Dato | Ruta | Resultado | Decisión |
|---|---|---|---|
| Dengue | PDF semanal del CDC (SE 49) | 18,55 MB a 11–15 kB/s: más de 20 minutos, y una semana más viejo | No |
| Dengue | Sala interactiva del CDC | 60 s para los 25 departamentos, 66 kB, SE 50; los departamentos suman el total nacional | **Sí**, solo cuando cambia su fecha de corte |
| Impacto humano | Portal del INDECI | No responde fuera del Perú | No |
| Impacto humano | Copia del recolector del Perú | Trae 6 reportes de hechos sueltos de los cerca de 40 diarios: sumarlos contaría de menos | No |
| Impacto humano | Capa de emergencias del INDECI (GEOSINPAD), con la evaluación de daños de cada una | No responde fuera del Perú; al recolector del Perú sí le responde ese servidor. De enero a mayo de 2017 queda a menos del 3 % del balance oficial, pero la copia de noviembre de 2026 no traía daños después de mayo | Falta medir desde el Perú si está al día |
| Impacto humano | Seguimiento del CENEPRED | Responde; el último informe es del 6 al 12 de agosto | No |
| Impacto humano | Acumulados citados en la prensa | Fechas irregulares; el último encontrado es del 20 de marzo | Registro manual |
| Vías | API de la SUTRAN | 403, «Acceso no autorizado»: solo atiende a su propio mapa, y no se rodea | No |
| Vías | Reporte diario del MTC | 2,8 MB en 2 s; 126 tramos, 7 interrumpidos el 24; los cinco últimos se leen y cuadran con su resumen (uno, con un tramo de diferencia) | **Sí**, una vez por reporte |
| Agua | SEDAPAL | Solo Lima y Callao, y sin datos | No |
| Agua | Registro de la SUNASS | 31 días: 12 MB en 23 s, 1 397 cortes; 3 días: 1,5 MB en 9 s | **Sí**: el mes una vez al día y 3 días cada hora |
| Diarreas y respiratorias | Boletines en PDF del CDC (SE 48) | 600 kB en unos 45 s y 200 kB en 17 s; la tabla de los 25 departamentos suma el total | **Sí**, una vez por edición |
| Leptospirosis | Boletín en PDF del CDC (SE 48) | 5,4 MB en 7 min 34 s; las muertes por departamento suman las 92 del texto. Los casos por departamento están solo en una imagen | **Sí**, una vez por edición, en una corrida aparte |
| Alimentos | Boletín diario del MIDAGRI | 800 kB en 1,2 s; se leen 14 de los 15 de diciembre (al del 17 le falta el texto) | **Sí**, una vez por boletín |
| Conflictos | Reporte de la Defensoría | HTML de 3 MB en 1,5 s | **Sí**, una vez por mes |

El mapa de la portada del reporte de la Defensoría no se actualiza: el de setiembre y el de octubre dicen lo mismo. Se lee la
tabla por departamento, y solo si sus filas suman el total nacional.

La aplicación del CDC es irregular: el 24 de diciembre respondió entera en 60 s y, menos de una hora después, dos veces no
terminó en 190 s. Por eso va al final de la corrida, se guarda lo que alcanza a llegar, la hora siguiente se pide solo lo que
falta y, si una edición nueva no llega, sigue la anterior con su fecha.

El reporte del MTC cubre solo la red vial nacional, y trae nombres y teléfonos: se leen el departamento y el estado de cada
tramo, la vía, el kilómetro, el lugar, la fecha y la primera línea del hecho; del resto del texto solo se busca si se pasa por un
carril, por horas o de manera limitada, y no se copia. El distrito se ubica por sus tres nombres; si uno no figura, queda el departamento.
El libro conserva la fecha del primer daño: si un tramo cambia de estado de un reporte al siguiente, rige el día del cambio. Si a un tramo le falta uno de
esos datos se dice; no tumba los conteos. Un corte de agua cuenta entre su inicio y la hora en que la empresa **prevé** reponerlo: el registro no
confirma que haya vuelto. La oficina de Lima de la SUNASS incluye al Callao.

Las diarreas y las respiratorias son episodios, no personas, y las respiratorias son solo de menores de 5 años: el boletín no
siempre lo dice, pero su razón por habitante solo sale con esa población, y se comprueba en cada edición. El ingreso de
alimentos mide el Gran Mercado Mayorista de Lima, no el país, y se compara con el promedio de los cuatro últimos días iguales.
Los datos son de EMMSA; el boletín, del MIDAGRI.

## Hechos sueltos y protestas

Un corte de agua, una vía cortada o una protesta van uno por uno en una fuente aparte (`HORAS_HECHO`): su hora es la de inicio, y
un corte del día 8 que sigue abierto no está atrasado. Solo se listan los que la corrida acaba de leer: si el registro no
responde, no se muestra ninguno; si respondió con datos viejos, la lista queda «atrasada» sin decir que falló. Un corte solo de alcantarillado va aparte (`corte-desague`): no suma como corte de agua ni lleva color. La lista de la SUNASS da departamento, empresa y oficina zonal, **no provincia**: el
distrito está en la ficha de cada corte, y lo agrega `ext_sunass_detalle` desde la rama `data-cortes-agua`. Esa tabla se escribe una vez al día si el
equipo que la hace está encendido; un corte que aún no está en ella sale con su departamento y la pantalla lo dice. Las dos horas de reposición que
trae el registro difieren poco y vale la más tardía; si distan más de tres días, una está mal escrita y vale la más temprana.
Los cortes del último mes (al 25 de diciembre de 2026) fueron imprevistos en 7 de cada 10 casos: 969 de 1 374.

El reporte mensual de conflictos sale con uno o dos meses de atraso, así que un conflicto nuevo no se ve en él. Las notas diarias
sí lo traen. `es_protesta` exige que el título nombre una protesta, huelga, bloqueo, disturbio o enfrentamiento ocurrido, y descarta las que
dicen que terminó o hablan de años anteriores. Se leyeron a mano los 476 títulos del 20 de setiembre al 25
de diciembre: diez nombraban una protesta y en los diez la regla decidió bien si contarla. Se ajustó con esos mismos títulos y no se midió con otros.
Cuenta lo que la Defensoría informa, no todas las protestas del país.

## Electricidad

OSINERGMIN muestra los cortes que reportan las empresas en los últimos 30 días. Se cuentan los que empezaron en las últimas 24 horas,
sin los repetidos ni los que la fuente retiró, y se listan uno por uno, una vez por departamento. Los usuarios son del corte entero: no se suman.

* **«Sin hora de retorno» no prueba que siga cortado.** En los 30 días hasta el 28 de diciembre de 2026, 116 de 485 fallas nunca la
  recibieron. Por eso el color dura 24 horas; hasta las 72 se lista sin color y lo dice.
* **Color, por acuerdo del equipo.** Solo un corte imprevisto aún sin retorno: rojo si afecta a 50 000 usuarios o más, o si pasa de 8
  horas y su retorno previsto no ha llegado; naranja si no. Sin hora de retorno, las horas solas no lo llevan a rojo. Uno terminado o programado no lleva color.
* **Las empresas registran tarde.** La mitad de los cortes se anotó en menos de 4,6 horas y uno de cada diez tardó más de 25. Sin ninguno, la
  fila dice que no se registraron, no que no hubo.
* El detalle que escribe la empresa es texto libre y no se muestra.

## Combustible, medicinas y precios por ciudad

**Combustible y gas.** El MINEM declara en emergencia el suministro y lo termina con otra norma: `ext_minem` empareja las dos por
producto y lugar, y respeta el plazo que la norma diga. Una ampliación mueve ese plazo. Si la búsqueda no responde, las abiertas se
listan como atrasadas hasta 72 horas, con la fecha de la última lectura. Una norma que parece cambiar una
emergencia y no se entiende se avisa durante siete días. Una declaratoria no dice que ya no haya gas. La escasez de un grifo o de
una ciudad sin declaratoria no sale aquí: la cuentan la prensa y OSINERGMIN, y se registra a mano.

**Medicinas.** Las existencias por establecimiento (DIGEMID) rechazan la lectura automática y no se rodean. La Contraloría sí
publica qué encontró en los pocos que visita: donde no hay nota no se sabe, y no se dice «abastecido». La regla lee el título y los
primeros 520 caracteres. Se etiquetaron a mano las 42 notas del 18 de junio al 21 de diciembre de 2026
(`python/tests/fixtures/tablero/contraloria-etiquetadas.json`): eligió 11 y acertó en 10, y no dejó fuera ninguna. El error es una
nota sobre insumos para reparar equipos. Se ajustó con esas mismas notas y no se midió con otras.

**Precios.** El INEI no publica la canasta básica por departamento ni por provincia. Lo más cercano es el alza anual del índice de
precios en 26 ciudades, y con ese nombre se muestra.

La búsqueda de gob.pe se pide sin el parámetro `sheet`, que su `robots.txt` no permite.

## Titulares

Cuentan notas de prensa de las 24 horas anteriores a la publicación del sitio, no hechos comprobados: un mismo huaico sale en
varias. No llevan nivel. Una dimensión se publica si su regla acierta en 85 de cada 100 titulares etiquetados a mano
(`python/tests/fixtures/tablero/titulares-etiquetados.json`). La regla se ajustó con los del 10 al 17 de diciembre y se
midió con todos los que eligió entre el 18 y el 24:

| Dimensión | Aciertos | ¿Se publica? |
|---|---|---|
| Transporte | 44 de 44 | Sí |
| Agua | 6 de 8 | No |
| Social, alimentos | Menos de 20 titulares en 14 días | No |

Son 44 y no 100 porque no hubo más. No se midió cuántos titulares válidos deja fuera. Si solo contaran las notas que dicen
que la vía quedó cerrada, serían cerca de 8 de cada 10: por eso el nombre dice «carreteras afectadas» y no «vías bloqueadas».

## Tamaño

La meta era 300 kB y el documento pesa cerca de 570 kB. La diferencia son los distritos cuyo aviso no es el de su provincia (519 el 24
de diciembre): sin ellos una agencia en amarillo saldría en rojo, porque la provincia lleva el nivel más alto de los suyos.
Si pasa de 900 kB (la ingesta acepta 1 MB), se quitan esos distritos, se dice en la fuente y se registra `tablero-recortado`.

## Memoria entre corridas

`--estado` guarda el corte de las 07:00 de Lima (para «desde ayer»), el último número de aviso, el ritmo de cada estación, la
última sala de dengue, los últimos reportes de conflictos, de vías, de salud y del mercado y los cortes de agua abiertos. En Actions vive en la caché. Si se pierde, la corrida siguiente
tarda uno o dos minutos más y no hay «desde ayer» hasta el otro día.

`tablero-lento.yml` baja aparte lo que no cabe en la corrida de cada hora y lo deja en otra caché, que `externo --lento` suma a
la memoria. Si una edición nueva no llega o no se entiende, esa corrida falla, el tablero sigue con la anterior y su fecha, y al
día siguiente se vuelve a intentar.

## Vigilancia

`.github/scripts/tablero-vigila.cjs` pregunta a `/api/tablero/salud` hace cuánto llegó el último documento. Pasadas 3 horas abre
una incidencia y la cierra cuando vuelve a llegar uno. Lo corren `tablero.yml` después de cada envío, que ve uno que falla, y
`watchdog.yml` cada 6 horas, que ve si `tablero.yml` dejó de correr.

GitHub no garantiza la hora de una corrida programada. Con un turno por hora, entre las 22:33 UTC del 24 de diciembre y las 05:00
UTC del 25 llegó una corrida de seis. Por eso `tablero.yml` pide cuatro turnos por hora y `.github/scripts/tablero-turno.cjs` se
salta el que llega con un envío de hace menos de 45 minutos. Falta medir si alcanza; si no, tendrá que lanzarlo algo fuera de
GitHub.

## Eventos

Cada corrida los deja en su resumen y no abren issues: una fuente que falla una hora y vuelve a la siguiente abriría y
cerraría uno cada vez. La pantalla ya muestra el motivo de cada hueco.

| Código | Significado | Qué hacer |
|---|---|---|
| `tablero-fuente-caida` | La fuente no respondió, bloqueó el pedido o cambió de formato | Leer el motivo; si dura un día, abrir la fuente a mano |
| `tablero-lector-roto` | El lector falló con un error que nadie previó | Es un error del código: guardar la respuesta y agregar el caso a las pruebas |
| `tablero-fila-ilegible` | Una o pocas filas no se leen y las demás sí (hasta 5 %) | Nada, salvo que crezca |
| `tablero-lista-atrasada` | La fuente respondió, pero su último reporte es viejo: sus hechos no se listan | Nada; si dura varios días, mirar si la fuente dejó de publicar |
| `tablero-fenomeno-nuevo` | El SENAMHI usa un tipo de aviso sin clasificar; se cuenta como lluvia | Clasificarlo en `ext_senamhi.py` |
| `tablero-distrito-desconocido` | Un distrito de la capa no tiene código del INEI con ese nombre | Agregar el nombre a la tabla de lugares |
| `tablero-recortado` | El documento pasaba de 900 kB y se quitaron los distritos | Nada, si fue un día con avisos en todo el país |

## Cambios de formato

`python -m tools.deriva_tablero` aplica cada cambio conocido (una clave renombrada, otra escala, coma decimal, hora sin zona, capa
vacía, archivo cortado) a cada respuesta archivada. Falla si un indicador vigente cambia de valor sin que nada avise. No puede
ver un cambio que caiga dentro de la misma escala, por ejemplo que el SENAMHI invierta 2 y 3.
