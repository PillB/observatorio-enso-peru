# Tablero: datos externos

`python -m enso.tablero.externo` arma en cada lectura el documento `tablero-externo/2` ([contrato](contrato/externo.schema.json); `/1` es el mismo con los campos vacíos escritos, y la pantalla y el servidor aceptan los dos). El `nivel` de una fila va sin el nombre de su escala (`escala`):
lo que dicen hoy las instituciones, para la mitad izquierda de la pantalla «Cómo amaneció». `tablero.yml` lo comprueba y lo
envía a `/api/tablero/ingesta/externo`.

```
cd python
python -m enso.tablero.externo --out /tmp/externo.json --estado /tmp/estado.json --modo real
python ../docs/tablero/contrato/validar.py externo /tmp/externo.json
```

Salidas: 0, publicó; 1, ninguna fuente respondió (el documento se escribe y lo dice); 2, no pudo correr.

## Reglas

- **Un hueco no es un cero.** Si una fuente no responde o cambió, sus indicadores quedan `sin_dato` con el motivo. Las
  demás no cambian.
- **Un nivel fuera de su escala no se adivina.** Hay una sola tabla de traducción (`ext_base.RANGOS`): el SENAMHI publica
  tres escalas con números parecidos (avisos 1 a 4, SONICS 1 a 3, estaciones −1 a 3).
- **Un rechazo se diagnostica antes de dar la fuente por perdida.** Un 403 pedido desde un solo lugar no dice por qué: se anota desde
  dónde se pidió y con qué nombre, y se prueba con nuestro nombre fuera del Perú y en el Perú. Es un «no» si también rechaza al equipo del
  Perú con nuestro nombre, si pide autorización o si muestra una comprobación de robots: eso no se rodea, y se busca otra fuente oficial, se
  pide acceso o una persona anota el dato. Las causas y las rutas de hoy están en [`registry/RUTAS.md`](../../registry/RUTAS.md).
- **De 1 a 4 personas no se da el número**, y tampoco el que dejaría saberlo restando del total (`ext_ocultos.py`).
- **Una fila que cuenta lugares dice cuántos hay en cada nivel.** Su color es el del peor, y su texto los reparte: «152 en nivel 4
  (rojo), 271 en nivel 3 (naranja), 315 en nivel 2 (amarillo)». Vale para los distritos en aviso de quebradas y las estaciones de río.
  La de quebradas dice además hasta cuándo rige: su capa solo trae el día en que empieza.
- **El color de hoy sale del mapa de hoy.** El de mañana no lo cambia hasta las 00:00 de Lima.
- **Un mapa que el SENAMHI canceló o reemplazó no cuenta.** El reemplazado sale cuando se ve el aviso nuevo: uno posterior, del
  mismo fenómeno, que cubre al menos la mitad de sus distritos. Es la regla del sitio (`avisos_cerrados.py`).

## Fuentes

| Fuente (`id`) | Clase | Vence a las | De dónde sale |
|---|---|---|---|
| `senamhi-avisos` | aviso | 3 h | GeoServer, capa `g_aviso:view_aviso`, por número y día |
| `senamhi-umbrales` | observado | 3 h; cada estación, 2 h | GeoServer, `g_umbrales:umbrales_precipitacion`. La lectura viene por hora cerrada y se vuelve a leer cada hora y media: con 2 h vencía en cada vuelta |
| `senamhi-rios` | observado | según el ritmo de cada estación | GeoServer, estaciones hidrológicas |
| `senamhi-embalses` | observado | 7 días | GeoServer, `g_dbphisis:reservorios`. Los ocho de la fila siguiente salen de ahí solo si su dato es más nuevo que el de la AUTODEMA o si esta no responde |
| `autodema-embalses` | observado | 7 días | Tablero público de la AUTODEMA (SIMHEI), cuencas Chili y Colca: volumen útil diario de ocho represas, dividido entre su volumen útil total |
| `pechp-chira-piura` | observado | 36 h desde las 07:00 de su fecha | Informe diario del Proyecto Especial Chira Piura (Gobierno Regional de Piura), un CSV por día: caudal de las 07:00 y máximo de 24 horas en ocho puntos y a la salida de Poechos, lo que entró a la represa, su volumen y la lluvia de hasta 12 puntos. Sin nivel: el informe no trae umbrales. El máximo en Sullana lleva un color provisional del equipo |
| `senamhi-quebradas`, `senamhi-expuestos-*` | aviso | 38 h desde las 00:00 de su fecha | GeoServer, grupo `g_acti_quebrada` |
| `inaigem-lagunas` | observado | 3 h | Datos públicos del visor del INAIGEM (`monitoreo-api.inaigem.gob.pe/api/public/`): el semáforo de las cinco lagunas glaciares con estación y, de cada una, su nivel y su umbral crítico |
| `senamhi-sonics-vias` | modelo | al terminar el día | GeoServer, SONICS vial: la capa cuyo día es hoy, según `SONICS-PRONOSTICO-0k` |
| `mtc-vias` | reporte | 36 h desde las 00:00 de su fecha | `vias_mtc.csv` de la rama `data-vias-mtc`, con los reportes de la mañana y de la noche; si falta, no sirve, no es del último reporte de `vias_mtc_reportes.csv` (cuando esa lista exista), no cuadra con el resumen del MTC o es más vieja, el libro de Excel más nuevo de los dos que el centro de emergencias del MTC sube cada día a gob.pe, el de la mañana y el de la noche, cada uno en su página. El de la noche cuenta desde las 12:00. `vias:<departamento>` y `vias-provincia:<provincia>` cuentan todos los tramos del reporte, también las demoras de hace semanas que no se listan. Si el reporte escribe mal la provincia, se toma la de su distrito cuando en el departamento hay uno solo con ese nombre; si no alcanza, el tramo cuenta en su departamento como «Provincia sin precisar» |
| `minem-emergencias`, `minem-emergencia` | reporte | 36 h; cada una, hasta que otra norma la termine o venza su plazo | Normas del MINEM en la búsqueda de gob.pe (RSS) |
| `contraloria-medicinas`, `contraloria-faltantes` | reporte | 36 h; las notas, 30 días | Notas de la Contraloría en la misma búsqueda |
| `ayuda-alimentaria`, `ayuda-alimentaria-lugares` | reporte | 36 h; las notas, 30 días | Notas del PAE, el INDECI y el MIDIS en la misma búsqueda: a qué lugares va la ayuda en alimentos |
| `copernicus-inundado` | observado | 7 días | Copernicus GFM, servidor de mapas público (`geoserver.gfm.eodc.eu`): agua fuera de lo normal que ve el radar de Sentinel-1, contada por distrito en Piura |
| `inei-precios` | reporte | 36 días | Informe mensual de precios del INEI, en PDF: alza anual en 26 ciudades |
| `sunass-cortes` | reporte | 24 h sin un corte nuevo | Buscador público del registro de interrupciones de la SUNASS |
| `sunass-detalle` | reporte | mientras el corte siga en curso | Del mismo registro: un hecho por corte, con tipo de interrupción, servicio afectado, motivo y reposición prevista. El distrito, las conexiones y la dirección salen de `cortes_sunass.csv`, en la rama `data-cortes-agua`. Las horas seguidas se cuentan con los tramos de esa tabla y las horas de inicio y retorno que el registro da en cada lectura. Si se juntan varios registros seguidos de una zona, `nivel.texto` dice también de cuándo a cuándo van y cuántos son («849 horas seguidas, del 01/12 09:00 al 05/01 18:00 en 2 registros»): la página no puede deducirlo. Si el corte de la tabla anotado más tarde tiene más de 36 horas, se perdió una lectura: no se publican los anunciados y el robot avisa |
| `agua-notas` | reporte | 7 días cada nota | Solo si una empresa calla (la que `sunass-cortes` nombra en «No anotan»). Cuatro búsquedas en gob.pe (Vivienda, OTASS, ANA y Defensa) y, si la que calla es la EPS Grau, también las notas de ella. Salen las tres más nuevas que nombran ese departamento, o que son de su empresa, y hablan de una falta de agua o de que vuelva (`agua-nota`), con su título y su enlace. No suman a los cortes ni llevan color: una nota no dice las horas. Medida el 29 de diciembre de 2026 en las 100 notas de esa noche: halla las 11 que lo son y una de más, una capacitación que no nombra un departamento y por eso no sale. De las 25 de la EPS Grau, halla seis que hablan de una falta y se le escapan cinco que cuentan una avería sin decirlo. Si el título dice que el agua ya volvió, la nota no sale. Es la misma muestra con que se escribió la regla |
| `osinergmin-luz`, `osinergmin-cortes` | reporte | 24 h sin un corte nuevo; cada uno, 72 h | Un pedido a OSINERGMIN en cada corrida, con los últimos 30 días (`ext_luz_directo.py`). Si no responde o cambia de forma, `cortes_luz.csv` de la rama `data-cortes-luz`, que escribe el flujo `n8n/cortes-luz` (PR 319): las cuentas cuentan las 24 horas que terminan con ella y salen atrasadas («Copia de las 24 horas hasta…»), la ficha dice «Copia con datos hasta…», y el reporte de la corrida, `tablero-luz-por-copia` |
| `mtc-tramos` | reporte | mientras el tramo siga afectado | Del mismo libro: un hecho por vía nacional cerrada (`tramo`), con paso limitado (`via-limitada`) o restringida sin más detalle (`via-demora`, solo las de los últimos 7 días). De las dos primeras, también el tramo y la ruta alterna que escribe. Si el reporte se atrasa, la lista sigue hasta 72 h con su fecha |
| `mtc-notas` | reporte | mientras el reporte dé el tramo por cerrado | Las nueve últimas notas de prensa del MTC, en `noticias.json` de gob.pe: las que nombran juntos los dos extremos de un tramo cerrado (`via-nota`) |
| `defensoria-notas`, `defensoria-protestas` | reporte | 96 h sin una nota nueva | Notas diarias de la Defensoría, por la API pública de su WordPress |
| `midagri-mercado` | reporte | 6 días | Boletín en PDF de cada día hábil, en la página del mes de gob.pe |
| `midagri-precios` | reporte | 6 días | Dos boletines en PDF de cada día hábil: el del Gran Mercado Mayorista y el de aves |
| `cdc-diarreas`, `cdc-respiratorias` | reporte | 13 días | Salas interactivas del CDC. Si una no responde y no hay nada guardado, su boletín en PDF, que va dos semanas detrás |
| `cdc-leptospirosis` | reporte | 7 días | Sala situacional diaria del CDC |
| `cdc-leptospirosis-boletin` | reporte | 21 días | Boletín en PDF, que baja `tablero-lento.yml` una vez al día: el cambio frente al año anterior, que la sala diaria no da |
| `minsa-camas-dengue` | observado | 48 h | Panel público de Power BI del MINSA (Dirección de Operaciones en Salud): camas que cada hospital declara por la mañana. No están EsSalud ni los privados |
| `essalud-camas` | reporte | 62 días desde el fin del mes | Libro mensual «EsSalud en Cifras», en gob.pe: camas de cada hospital de EsSalud y cuántas estuvieron ocupadas en promedio ese mes (pacientes día entre los días del mes). No dice cuántas hay libres hoy y no se suma con las del MINSA. Los departamentos salen de la red o, en las que atienden en varios, de cada hospital |
| `clinicas-camas` | reporte | 75 días desde el fin del mes | Archivo mensual «Recursos de salud» de SUSALUD: las camas que informó cada establecimiento privado, sumadas por departamento. Son las instaladas, no las libres, y es un mínimo: una clínica que no informó no está. No cuentan Barton ni Kaelin, que ya están en el libro de EsSalud, ni una fila con más de 300 camas. Su portal solo responde en el Perú: lo baja el recolector de allá y se lee de su rama |
| `cdc-dengue` | reporte | 13 días la semanal, 7 la diaria | Las dos salas del CDC: la de corte más nuevo, entera. La población y el pico de 2023 a 2025 salen siempre de la semanal. El enlace de cada cifra lleva a la sala de donde salió (`Lectura.pagina` y `_enlaza`) |
| `defunciones` | reporte | 3 días | Archivo abierto del SINADEF (Minsa). El recolector del Perú lo cuenta cada noche y deja los totales en la rama `data-peru` |
| `defensoria-conflictos` | reporte | 62 días | Reporte mensual, página HTML |
| `enfen` | reporte | 20 días, o dos días después del comunicado anunciado | Copia publicada por este observatorio |
| `titulares` | reporte | 30 h | Noticias agrupadas por este observatorio |
| `declaraciones` | reporte | 72 h desde la nota | De la misma copia: lo que una autoridad dijo o decidió, según el titular de un medio (`declaracion`). Sin valor ni nivel |
| `coen-reportes` | reporte | 48 h | Reportes de emergencia del COEN, en PDF, que el recolector del Perú deja en la rama `data-peru`. Fallecidos, desaparecidos y viviendas destruidas por distrito, estas con el día de su reporte; heridos, damnificados y afectados por departamento. **Es un mínimo**: solo las emergencias cuyo reporte se leyó. Si falta leer alguno, cada fila dice cuántos y no se compara con ayer |
| `indeci-impacto` | manual | 24 h | Se anotan a mano en la consola |

Las fuentes de clase `manual` salen siempre en `sin_dato`, con su motivo y su enlace (`ext_manual.py`). Lo que se anota en la
consola va aparte, como «Hecho externo a mano» ([interno](interno.md)): quien lo anota escribe la fuente y hasta cuándo vale.

## Rutas comparadas

Medido el 24 de diciembre de 2026 desde un servidor fuera del Perú. El dengue y el impacto humano se midieron otra vez el 28 y el
29, con el mismo resultado. El 29, la sala del CDC entregó los 25 departamentos y el total en 52 s (64 kB, SE 50); el PDF seguía en
la SE 49, a 9 kB/s, y el de la SE 50 no estaba publicado. Son tres mediciones y la decisión no cambia. Los títulos de las 20
noticias que lista el INDECI no anuncian un acumulado nacional, la primera página de publicaciones del CENEPRED no trae otro
seguimiento, y una búsqueda en la prensa tampoco encontró uno de diciembre.

| Dato | Ruta | Resultado | Decisión |
|---|---|---|---|
| Dengue | PDF semanal del CDC (SE 49) | 18,55 MB a 11–15 kB/s: más de 20 minutos, y una semana más viejo | No |
| Dengue | Sala interactiva del CDC | 60 s para los 25 departamentos, 66 kB, SE 50; los departamentos suman el total nacional | **Sí**, solo cuando cambia su fecha de corte |
| Impacto humano | Portal del INDECI | No responde fuera del Perú | No |
| Impacto humano | Reportes del COEN que baja el recolector del Perú | Desde diciembre trae los de las últimas 36 horas: 76 de lluvias y huaicos del 24 al 28 de diciembre, 63 emergencias. No están todas las anteriores | **Sí**, como mínimo: el nombre dice «al menos» y desde qué día |
| Impacto humano | Capa de emergencias del INDECI (GEOSINPAD), con la evaluación de daños de cada una | No responde fuera del Perú; al recolector del Perú sí le responde ese servidor. De enero a mayo de 2017 queda a menos del 3 % del balance oficial, pero la copia de noviembre de 2026 no traía daños después de mayo | **No**: el 28 de diciembre, en dos lecturas, respondió 200 al recolector del Perú con 0 emergencias desde el 1 de junio de 2026. Sirve para el histórico, no para esta temporada |
| Impacto humano | Seguimiento del CENEPRED | Responde; el último informe es del 6 al 12 de agosto | No |
| Impacto humano | Acumulados citados en la prensa | Fechas irregulares; el último encontrado es del 20 de marzo | Registro manual |
| Ríos | Informe diario del PECHP (`servicios.regionpiura.gob.pe/datosh`) | 21 informes de 2017 a 2026 con las mismas 27 filas; el del 29 de diciembre ya estaba a las 10:17. El servidor no manda su certificado intermedio: va en `ca-intermedios.pem` y la verificación sigue puesta | **Sí**, en cada corrida: el de hoy o, si no salió, el de ayer |
| Lluvia | Radar de la UDEP (`ecrmm.udep.edu.pe`) | Una imagen nueva cada minuto y medio, sin los números detrás | Solo como enlace |
| Impacto humano | SIREED, panel de Power BI del MINSA enlazado en gob.pe | Abierto. Se comparó el 29 de diciembre con los reportes del COEN. En los desastres grandes repite lo mismo, y más tarde: en San Gabán, 61 fallecidos y ningún desaparecido, contra 64 y 44. De 187 hechos de lluvia y suelo de diciembre, uno trae un establecimiento de salud inoperativo; 152 traen uno que sigue atendiendo. Entre el 1 y el 23, antes del primer reporte del COEN que leemos, tiene 10 fallecidos que ahí no están. Tiene una columna con el nombre de quien registra, que no se pidió | No: sumarlo contaría dos veces a los mismos fallecidos |
| Dengue | CSV de la plataforma de Datos Abiertos | La ficha abre; el archivo respondió 418, página de bloqueo, a GitHub. Desde el Perú no se probó: falta saber si la causa es el lugar | No: la sala del CDC publica antes |
| Vías | API de la SUTRAN | 403, «Acceso no autorizado»: solo atiende a su propio mapa. No cambia con el lugar ni con el nombre. En el Tablero va solo el enlace a su página | No |
| Vías | Reporte diario del MTC | 2,8 MB en 2 s; 126 tramos, 7 interrumpidos el 24; los cinco últimos se leen y cuadran con su resumen (uno, con un tramo de diferencia) | **Sí**, una vez por reporte |
| Agua | SEDAPAL | Solo Lima y Callao, y sin datos | No |
| Agua | Registro de la SUNASS | 31 días: 12 MB en 23 s, 1 397 cortes; 3 días: 1,5 MB en 9 s | **Sí**: el mes una vez al día y 3 días cada hora |
| Diarreas y respiratorias | Boletines en PDF del CDC (SE 48) | 600 kB en unos 45 s y 200 kB en 17 s; la tabla de los 25 departamentos suma el total | Respaldo desde el 28 de diciembre |
| Diarreas y respiratorias | Salas interactivas del CDC | SE 50 el 28 de diciembre, dos semanas por delante del PDF; diarreas en unos 40 s con sus 25 departamentos, respiratorias en 20 s | **Sí**, una vez por edición |
| Respiratorias de toda la población | Las mismas salas y los boletines | El CDC las cuenta solo en menores de 5 años. La neumonía sí viene en cinco grupos que cubren todas las edades | La suma de los cinco, si llegaron los cinco |
| Camas | Panel de Power BI del MINSA | Abierto, 1 s, corte de las 9:18 de ese día; 245 hospitales suman los totales de sus tarjetas | **Sí**, en cada corrida. Solo se piden cantidades de camas, los campos de una lista cerrada (`ext_camas.CAMPOS`) |
| Camas de EsSalud | Libro mensual «EsSalud en Cifras», en gob.pe | El 1 de enero de 2027, el de noviembre, subido el 11 de diciembre: 102 establecimientos, 9 156 camas, 87,6 % de los días cama usados. Sus hospitales suman el total de cada red y del país | **Sí**, una vez por libro; sus páginas se miran cada 12 horas |
| Camas de las clínicas | [Recursos de salud](http://datos.susalud.gob.pe/dataset/consulta-recursos-de-salud-2026), archivo mensual de SUSALUD | Solo responde en el Perú. El de noviembre de 2026, subido el 22 de diciembre: 5 450 establecimientos; los privados, 6 868 camas en 317, sin los dos que ya cuenta EsSalud | **Sí**, una vez por mes |
| Camas de las clínicas | RENIPRESS, archivo mensual en datos abiertos | Responde y está al 31 de diciembre de 2026. Trae los establecimientos privados con internamiento, pero ya no el número de camas. La copia de 2017 sí tenía esa columna, vacía en todos los privados | No hay camas que leer |
| Camas de las clínicas | Registro F500.2 de SUSALUD (libres y ocupadas, de todos los subsistemas) | La ficha abre; el archivo está en `drive.minsa.gob.pe` y responde 403. La copia del portal de SUSALUD termina el 2 de noviembre de 2022 | No se lee |
| Camas de las clínicas | REUNIS, del MINSA | 403 | No |
| Camas de las clínicas | [Indecopi, reporte de medicamentos en clínicas](https://cdn.www.gob.pe/uploads/document/file/2153419/Reporte%20de%20mercado%20de%20comercializacion%20de%20medicamentos%20en%20clinicas.pdf), cuadro 5, con datos de SUSALUD | 5 521 camas de 215 clínicas en 2020, por departamento; el Callao no va aparte. Sus filas suman el total | No: es de 2020 |
| Camas de las clínicas | Producción en hospitalización (D1) de SUSALUD | Responde en el Perú. Trae una fila por servicio: sumar sus camas da 11 566 en noviembre, más que las instaladas. Las cifras cuadran entre sí en 83 clínicas, con 2 148 de las 6 868 camas | No: cuenta de más, y la ocupación solo saldría de esas 83 |
| Camas de las clínicas | Anuario 2025 y boletín del tercer trimestre de 2026 de SUSALUD | Responden. No traen camas por institución | No |
| Camas de todos los sectores | INEI, compendio estadístico | 55 135 en 2024, por departamento y sin separar quién las tiene | No: no dice cuántas son de clínicas |
| Leptospirosis | Boletín en PDF del CDC (SE 48) | 5,4 MB en 7 min 34 s; las muertes por departamento suman las 92 del texto. Los casos por departamento están solo en una imagen | Solo para el cambio anual, en una corrida aparte |
| Leptospirosis | Sala diaria del CDC | Corte de ese mismo día, en 1 a 3 s, con los 25 departamentos | **Sí**, una vez por corte y cada 6 horas |
| Alimentos | Boletín diario del MIDAGRI | 800 kB en 1,2 s; se leen 14 de los 15 de diciembre (al del 17 le falta el texto) | **Sí**, una vez por boletín |
| Muertes por toda causa | Archivo del SINADEF en el portal de datos abiertos | 418, página de bloqueo, desde un servidor y desde GitHub Actions, con nuestro nombre. Desde el Perú no se probó: el de `files.minsa.gob.pe` es del día y ya responde ahí | No |
| Muertes por toda causa | La copia que enlaza esa ficha, en `drive.minsa.gob.pe` | 403 desde fuera del Perú, sin anotar con qué nombre. Desde el Perú no se probó | No |
| Muertes por toda causa | El archivo diario del Minsa, en `files.minsa.gob.pe` | 403 desde fuera del Perú. Desde el equipo del Perú, con el nombre propio del robot, el 24 de diciembre a las 23:43 de Lima: 200 y el ZIP. Su `robots.txt` prohíbe todo a todos los robots; en las entidades públicas del Perú no decide | **Sí**, una vez por noche y desde el Perú |
| Muertes por toda causa | Copia archivada en Zenodo | 1,1 millones de registros, pero acaba en mayo de 2024 | No |
| Muertes por toda causa | `sinadef.appsbi.net`, un sitio independiente que cuenta el mismo archivo | 45 kB, con datos hasta la víspera. No dice quién lo opera | No: el oficial responde desde el Perú |
| Conflictos | Reporte de la Defensoría | HTML de 3 MB en 1,5 s | **Sí**, una vez por mes |

El mapa de la portada del reporte de la Defensoría no se actualiza: el de setiembre y el de octubre dicen lo mismo. Se lee la
tabla por departamento, y solo si sus filas suman el total nacional.

La aplicación del CDC es irregular: el 24 de diciembre respondió entera en 60 s y, menos de una hora después, dos veces no
terminó en 190 s. Por eso va casi al final de la corrida, se guarda lo que alcanza a llegar, la hora siguiente se pide solo lo que
falta y, si una edición nueva no llega, sigue la anterior con su fecha.

**Cuánto se le pide al CDC.** Sus salas son públicas, y se leen sin cargarlas:

| Qué | Cada cuánto |
|---|---|
| Página de la sala diaria (dengue y leptospirosis) | En cada corrida, cerca de una por hora: dice el corte |
| Tablas de la sala diaria | Con un corte nuevo. Con el mismo, cada 6 horas, por si el CDC corrige una tabla sin cambiar la fecha |
| Páginas de las tres salas semanales | Cada 3 horas |
| Tablas de las salas semanales | Una vez por edición. Lo que no llegó se vuelve a pedir en cinco corridas, a lo más |
| Lista de dengue por distrito (`tablero-dengue.yml`) | Dos lecturas al día: la segunda cubre una falla de la primera |
| Página de los boletines | Una vez por corrida. El PDF de leptospirosis, una vez por edición |

Dentro de una sesión, las consultas van de una en una, con medio segundo de descanso. El robot dice quién es, sigue el `robots.txt` y
ante un bloqueo no busca otra ruta. El flujo `n8n/datos-sanitarios` recorre la misma sala diaria: está apagado, y encenderlo pediría lo mismo dos veces.

El reporte del MTC cubre solo la red vial nacional, y trae nombres y teléfonos: se leen el departamento y el estado de cada
tramo, la vía, el kilómetro, el lugar, la fecha y la primera línea del hecho; del resto del texto solo se busca si se pasa por un
carril, por horas o de manera limitada, y si hubo huaicos, y no se copia. El MTC marca una sola causa por tramo: el 28 de diciembre de 2026 los siete
tramos cerrados de Arequipa figuraban como derrumbe, erosión o pérdida de plataforma, y el relato de los siete nombraba huaicos. Por eso la causa sale como
«derrumbe (hubo huaicos)». Un huaico posible, que se previene o que no ocurrió no cuenta (T300). El reporte cuenta tramos, no huaicos. El distrito se ubica por sus tres nombres; si uno no figura, queda el departamento.
El libro conserva la fecha del primer daño: si un tramo cambia de estado de un reporte al siguiente, rige el día del cambio. Si a un tramo le falta uno de
esos datos se dice; no tumba los conteos. Un corte de agua cuenta entre su inicio y la hora en que la empresa **prevé** reponerlo: el registro no
confirma que haya vuelto. La oficina de Lima de la SUNASS incluye al Callao: se separan con el distrito de la ficha de cada
corte. Si uno aún no la tiene, la zonal dice si puede ser de ahí: en los 538 cortes de Lima del 28 de noviembre al 28 de diciembre de 2026 que ya tenían
distrito, los 37 del Callao fueron de la zonal Callao de SEDAPAL, que tuvo otros 3 en Lima. Mientras uno pueda ser del Callao, no se dice «cero».

Las diarreas y las respiratorias son episodios, no personas, y las respiratorias son solo de menores de 5 años: el boletín no
siempre lo dice, pero su razón por habitante solo sale con esa población, y se comprueba en cada edición. El ingreso de
alimentos mide el Gran Mercado Mayorista de Lima, no el país, y se compara con el promedio de los cuatro últimos días iguales.
Los datos son de EMMSA; el boletín, del MIDAGRI.

## Embalses

El SENAMHI copia a su capa lo que le dan los operadores, cada uno a su ritmo. El 28 de diciembre de 2026 cinco de 24 tenían más de
7 días. La AUTODEMA opera ocho de ellos y publica su volumen cada día: con ella El Frayle pasó del 12 de noviembre al 28 de diciembre.
Su `lectura` viene en metros cúbicos aunque la unidad diga «Hm3», y un número menor de 1000 se rechaza porque sería otra unidad. En las
mismas fechas los dos porcentajes difieren hasta 2,4 puntos, porque dividen entre totales distintos. `simhei.autodema.gob.pe` no tiene
`robots.txt` (404) y el de su API responde 401; el pedido es el mismo que hace su página pública, sin cuenta.

Quedan tres sin otra fuente que se pueda leer, y su fila lo dice:

| Embalse | Último dato del SENAMHI | Qué se buscó |
|---|---|---|
| Sistema de Lagunas (Lima) | 30 de noviembre | SEDAPAL: solo notas de prensa de otros años. COES: no lo trae |
| Jarumas (Tacna) | 15 de diciembre | Proyecto Especial Tacna: su sistema responde con una verificación antirobots, y no se rodea. COES: no lo trae |
| Lagunillas (Puno) | 17 de diciembre | PEBLT: sin tabla pública. COES: no lo trae. El informe del SENAMHI con ese embalse es del 26 de noviembre |

El reporte de embalses de la ANA (SNIRH) solo abre desde el Perú y no los mejora: su copia del 24 de diciembre
(`data/tablero/fen-2026-12-24/tablas/embalses.csv`) traía Jarumas y Lagunillas con las mismas fechas que el SENAMHI, y no traía Lagunas.

## Caudales del Chira y del Piura

El SENAMHI dice si una estación pasó su umbral, no cuántos metros cúbicos lleva el río ni cuánto suelta Poechos. Eso lo publica cada día quien
opera la represa. El 29 de diciembre de 2026, a las 07:00: 2 350 m³/s en el Chira en Sullana, 1 742 en el Piura en el puente Sánchez Cerro y
2 100 saliendo de Poechos.

- **Solo un caudal tiene color, y es provisional.** El máximo de 24 horas en la presa Sullana va en ámbar desde 1800 m³/s y en rojo desde 2500. El equipo lo aceptó el
  31 de diciembre de 2026 como provisional, porque ninguna institución publica un caudal de desborde para ese punto y los casos son pocos: desde 2016, con un máximo de 1300 a
  1799 hubo 0 desbordes reportados en 11 crecidas; de 1800 a 2499, 1 en 3; desde 2500, 4 en 6. El robot sigue sin enviar nivel: el corte está en `cortes-gravedad.js` y la
  pantalla dice que es del equipo y provisional. No cambia el nivel del SENAMHI, no entra en la franja de avisos ni en el titular y no cuenta como estación en rojo.
- **Por qué el máximo y no el de las 07:00.** Los cortes salieron de comparar máximos. En 25 de los 58 días con un máximo de 1800 o más, el de las 07:00 daría un color más bajo.
- **Los demás puntos no tienen color.** La Ardilla y El Ciruelo están antes de Poechos, y de los otros no hay evidencia. En el puente Simón Rodríguez, aguas abajo,
  `data/rios/casos.json` tiene desbordes de 2023 con unos 1325 a 1495 m³/s: bajo 1800 también puede haber agua afuera, y por eso el verde no dice «sin peligro». Una sede puede usar el caudal de las 07:00: si alguien confirma su umbral con el código del punto
  (por ejemplo `PECHP-SULLANA`), la ficha lo compara y lo rotula «cálculo propio».
- **Desde noviembre.** El lector pide los informes viejos de a 20 por corrida, del más nuevo al más viejo, y los recuerda. El caudal de las 07:00 y lo que entró
  a Poechos llevan `serie`, un valor por día y `null` donde el informe no lo trae. El máximo de 24 horas y la lluvia llevan `periodos`: el mayor y la suma. La
  lluvia es siempre un mínimo, porque el informe deja en blanco igual el día seco y el que no se leyó. Un periodo al que le falta un informe por leer no sale.
  El que no se pudo leer en tres corridas, de dos días distintos por lo menos, cuenta como un día sin dato: su periodo sale con «al menos», el registro lo nombra y se sigue pidiendo.
  Los 4200 m³/s de La Ardilla del 28 de diciembre van con la nota «sin confirmar».
- **Su lluvia no es la del SENAMHI.** El informe del 23 de diciembre trae 155 mm en Los Ejidos; la estación del SENAMHI en Piura dio 130. Son sitios distintos:
  van las dos, cada una con su fuente.
- **Una casilla de lluvia vacía no sale como cero.** El informe deja en blanco igual el día seco y el pluviómetro que nadie leyó.
- **Poechos tiene que cuadrar.** Entrada menos salida es el cambio de volumen. Si difieren en más de 1 hm³, la entrada sale sin dato y el robot avisa.
- **Una cifra que no puede ser quita solo su punto.** Un máximo del día menor que el caudal de las 07:00, un número negativo o uno sobre el tope
  dejan ese punto sin dato, y el robot avisa. Con más de dos en un informe, o con otras columnas u otra unidad, no sale nada: cambió el formato.
- **Lo que no detecta.** Un caudal mal escrito en un río: el informe trae un solo dato por punto. El 28 de diciembre dio 4 200 m³/s en Ardilla.
  Que el máximo del informe siguiente sea menor (3 178) no lo desmiente: pasa cada vez que el río baja.

## Ríos y lluvia donde no hay estación

El SENAMHI no tiene estaciones de río en el Callao ni en Pasco. El Callao muestra las del Rímac y del Chillón, que desembocan en él, y
la fila lo dice. Pasco no: ahí nacen los ríos, y una estación de Huánuco o de Junín no dice cómo están más arriba. En el Callao tampoco hay
estación con umbral de lluvia; el aeropuerto informa si llueve, pero no cuánto ni contra qué umbral, y no se usa.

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

## Tierra inundada

Ninguna fuente publica la altura del agua en una inundación. Se buscó el 29 de diciembre de 2026: ninguno de los 90 reportes de emergencia del COEN que
estaban guardados la da, la prensa la cuenta de vez en cuando («hasta dos metros») y la capa de estaciones de río del SENAMHI trae el color, no los metros.
Calcularla con la mancha de agua y el relieve no sirve en una llanura: el error del relieve es del tamaño de lo que se quiere medir. Lo que sí se puede leer es **cuánta tierra está inundada**.

Copernicus publica, unas horas después de cada pasada de Sentinel-1, dónde ve el radar agua que normalmente no está (`ext_inundado`). Sobre Piura pasa
a las 6 de la mañana cada 6 días. Cada corrida pide la lista de escenas; si hay una pasada nueva baja cuatro imágenes (20 MB, 8 segundos) y las cuenta por distrito.

* **Es un mínimo.** El radar no puede saber en ciudades, arena seca, cerros ni vegetación densa: cerca de 73 % de Piura, con su capital incluida.
* **Solo las pasadas de la madrugada.** Las de la noche marcan de 100 mil a 347 mil puntos de agua en meses secos: confunden el desierto con agua.
* **Solo Piura.** Se compararon fechas con y sin inundación en todo el país. En Tumbes marcó 77 ha el 29 de diciembre y 301 el 13 de agosto, sin lluvias; en
  Lambayeque, los arrozales dan miles de hectáreas cualquier diciembre. Ahí el número no diría nada, y no se publica.
* **Con un piso.** En 13 pasadas sin inundación (agosto a octubre de 2026, y diciembre de 2024 y 2025), Sechura llegó a marcar 1 038 ha y ningún otro distrito pasó de 8. Un distrito cuenta desde 100 ha; Sechura, desde 1 100.
* **Una pasada vale si cubre entera** a Piura, salvo la provincia de Huancabamba. Si a una escena le falta publicarse, se espera: sin la del sur faltaría Sechura y el total bajaría como si el agua se hubiera ido.

| Pasada | 17 nov | 29 nov | 5 dic | 11 dic | 17 dic | 23 dic | 29 dic |
|---|---|---|---|---|---|---|---|
| Hectáreas sobre el piso | 1 506 | 7 182 | 19 164 | 20 607 | 20 784 | 16 441 | 17 702 |

No lleva color: ninguna institución dice cuántas hectáreas son graves. Va con los ríos en la pantalla y llega con la dimensión `impacto`, porque lo ya inundado
no es un nivel del río: si falta, una sede no queda sin su aviso. Tampoco reemplaza un aviso del SENAMHI: es lo que había a esa hora, y no dice si el agua ya bajó.

## Lagunas glaciares

El INAIGEM pone un color a cada laguna que vigila, y el Tablero lo copia: no calcula ninguno. Amarillo es que el agua subió más de lo normal; naranja, que
su nivel es crítico y podría desbordarse; rojo, que el desborde es inminente.

* **Son cinco: Palcacocha, Carhuacocha, Gangrajanca, Lazohuntay y Upiscocha.** De las demás no se sabe, y el mapa las deja sin dato.
* **Un verde sin nivel no está comprobado.** El 28 de diciembre de 2026 Palcacocha y Carhuacocha salían en verde sin publicar su nivel, y se dice.
* **Una que falta en la lista, que figura inactiva o que trae un color desconocido queda sin dato**, no en verde. Un verde con medición de más de 3 horas queda atrasado. Un color alto se mantiene mientras el INAIGEM lo mantenga, y dice de cuándo es su medición. Si después no se puede saber (sale de la lista, figura inactiva o el INAIGEM no responde), la fila dice cómo estaba y a qué hora, por 72 horas; solo la baja antes un verde con su nivel, o uno sin nivel si tampoco lo publicaba estando alta. Una estación nueva se avisa (`tablero-laguna-nueva`).
* **No reemplaza la alerta del INAIGEM ni la del INDECI.** El Tablero se actualiza cada hora; un aluvión tarda minutos.
* Gangrajanca pasa a amarillo seguido por el oleaje: 14 veces en noviembre, según su informe mensual.

## Electricidad

OSINERGMIN muestra los cortes que reportan las empresas en los últimos 30 días. Se cuentan los que empezaron en las últimas 24 horas,
sin los repetidos ni los que la fuente retiró, y se listan uno por uno, una vez por departamento. Los usuarios son del corte entero: no se suman.

* **«Sin hora de retorno» no prueba que siga cortado, y una hora que ya pasó no prueba que la luz volvió.** En los 30 días hasta el 28 de diciembre de 2026, 116 de 485 fallas nunca la
  recibieron. Por eso sin esa hora el color dura 24 horas; hasta las 72 se lista sin color y lo dice. Con una
  hora que todavía no llega, sigue listado y con color: la empresa dice que la luz aún no vuelve. La hora que ya pasó se muestra como «Retorno anotado».
* **Color, por acuerdo del equipo.** Solo un corte imprevisto aún sin retorno: rojo si afecta a 50 000 usuarios o más, o si pasa de 8
  horas y su retorno previsto no ha llegado; naranja si no. Sin hora de retorno, las horas solas no lo llevan a rojo. Uno terminado o programado no lleva color.
* **Las empresas registran tarde.** La mitad de los cortes se anotó en menos de 4,6 horas y uno de cada diez tardó más de 25. Sin ninguno, la
  fila dice que no se registraron, no que no hubo.
* **Con datos de más de 24 horas no se dice cuántos hubo.** Sale sin dato, con su motivo: un cero diría que no hubo ninguno.
* El detalle que escribe la empresa es texto libre y no se muestra.

## Combustible, medicinas y precios por ciudad

**La historia corta (`serie`).** Algunos indicadores traen sus semanas desde octubre, o sus días desde el 1 de noviembre, y los mismos de un año antes:
dengue, leptospirosis, diarreas, respiratorias, neumonías, camas y agua. La forma está en el contrato y las reglas en `ext_serie`.

La tabla de la sala diaria omite al departamento sin casos. Si falta uno que ya tenía 20 o más en el año, no se usa: sigue el corte anterior, con su fecha,
y sale `tablero-fuente-caida` con el nombre del que falta. Sin esa regla, sus casos quedarían en cero y el país con menos. En las de hospitalizados y muertes, si falta uno así, esa tabla va como
«no se sabe» (`sin_dato`) y los casos siguen. Al empezar el año, los 20 se cuentan en las cuatro últimas semanas completas del anterior, y solo desde que la
semana 1 lleva siete días cerrada: antes, un departamento puede no haber notificado todavía.

En enero la sala diaria deja de mostrar el año anterior: la última lectura de 2026 se guarda aparte y vale, con su corte, hasta que 2027 tenga una semana
cerrada. Una semana leída antes de cumplir 14 días de cerrada no pasa por completa, y a los 28 días va como `null`; las de casos de dengue las completa la sala semanal. Las de leptospirosis, el
Observatorio de Clima y Salud del CDC (`tools.lepto_cierre`, en `tablero-lento.yml`): 25 libros por edición, solo en enero y mientras falte una semana.
De hospitalizados y muertes no hay otra fuente: `perdidas` dice qué semanas nadie va a completar, y el total desde noviembre se da sin ellas y las nombra («sin contar 13–26 dic»).

Lo leído vive en la caché de la corrida, y en enero ya no se puede volver a leer. `data/tablero/semanas-2026.json` es la copia: semanas 41 a 52 de casos,
hospitalizados, muertes y confirmados, por país y departamento, con `null` donde hay de 1 a 4 personas o restando se sabrían. `ext_fin_de_anio` la usa solo cuando
la sala ya muestra 2027, para las semanas que la memoria no tiene o leyó antes. Para renovarla mientras la sala siga en 2026, con lo que entregó el lector:
`python -m tools.semanas_anio CARPETA`.

**Los hechos desde noviembre (`acumula`).** El agua, la luz y las vías traen cuántos hechos empezaron cada día desde el 1 de noviembre, sin repetir: un corte que dura cuatro días cuenta
uno. Salen de las tablas públicas de cada recolector (`ext_acumulado`), y lo anterior a ellas, de `data/tablero/series-referencia.json`. `totales`, en la `serie` de las camas, es cuántas
camas había cada día. `previos`, en la fila del país y en las de Lima, son hasta 26 semanas de antes de `desde`: solo las lee el pronóstico de la semana próxima. La luz empieza el 28 de noviembre y las vías cerradas el 20 de diciembre: antes no se guardaban.
Cada cuenta termina en el último día completo que su tabla llegó a ver: los que faltan no son ceros, y `atraso` dice cuántos son. `juntos` son los registros de una sola falla del sistema eléctrico: cuentan en el total y no en el cambio.
`avisos-lluvia:PE` trae `nuevos`, los avisos de lluvia por el día en que empezaron, y `rojos`, 1 en cada día en que algún distrito tuvo uno rojo: la suma son días y no avisos.
`deptos` trae la misma cuenta en cada departamento, hasta el mismo día: `{"desde": "2026-12-01", "son": {"15": [22, 19, …]}}`. Sale solo de las tablas, sin la referencia: del agua se sabe por departamento desde el 1 de
diciembre, y por eso `desde` puede ser posterior al del país. Un corte de luz que toca dos departamentos cuenta en los dos. El departamento de una vía sale de `vias_mtc.csv`; si esa tabla no llega, no va `deptos`.

**Los ríos y los avisos de huaico de cada día (`altos`).** El SENAMHI y el INAIGEM solo publican lo de ahora. El robot anota cada día (`ext_altos`) el nivel más alto de cada estación de río, de cada distrito con aviso de huaico y de cada
laguna. `rio-umbral:PE` y `quebradas-distritos:PE` llevan por periodo cuántos lugares distintos llegaron a naranja o a rojo: `{"valor": 12, "rojos": 5, "desde": …, "hasta": …, "deptos": {"20": 7}}`. `desde` es el primer día que se
anotó, si es posterior al del periodo, y `minimo` dice que algún día no se leyó la fuente. Las lagunas solo se guardan: no hay una fila del país donde contarlas.

**La cifra ya calculada de un periodo (`periodos`).** Hay cifras que no salen de sumar ni de promediar días: el mayor caudal, o los lugares distintos que recibieron ayuda. También las del COEN, que
cuentan cada emergencia por el día en que ocurrió, y los lugares con falta de medicinas, que cuentan una vez el mismo hospital. Su lector las
manda hechas, cada una con `valor`, `desde` y `hasta`: `temporada` (desde el 1 de noviembre), `mes` (28 días) y `semana` (7). `minimo: true` se escribe «al menos», y `nota` (60 letras como
máximo) va junto al valor: «sin confirmar». Un periodo que no se sabe no se manda, y la pantalla deja la última lectura. No llevan variación, porque no hay con qué comparar. Si una fila trae
`periodos` y `serie`, manda `periodos`.

**Una empresa de agua que deja de anotar.** Un cero de la SUNASS vale solo si la empresa sigue anotando. Si tenía 8 cortes o más en un mes y
lleva 14 días sin ninguno, su departamento sale sin dato, con el nombre de la empresa y el día de su última anotación, salvo que otro corte
siga abierto ahí. Se midió en 17 mil cortes de octubre de 2025 a diciembre de 2026: en una semana cualquiera calla una de 47 empresas.

**Emergencia eléctrica.** El Decreto Supremo 034-2026-EM sale entre las emergencias de suministro, con su plazo. El plazo no está en la búsqueda:
se leyó del decreto y está escrito en `ext_minem._RIGE`. Una emergencia eléctrica nueva saldrá sin plazo hasta anotarlo ahí.
Mientras no llega su primer día sale como `emergencia-anunciada`: no cuenta como abierta ni lleva color, y «Lo que viene» dice desde cuándo.
Ese día pasa sola a `emergencia-suministro`. La R. M. 490-2026 lleva su plazo de la misma forma: del 19/11/2026 al 18/07/2027.

**Combustible y gas.** El MINEM declara en emergencia el suministro y lo termina con otra norma: `ext_minem` empareja las dos por
producto y lugar, y respeta el plazo que la norma diga. Una ampliación mueve ese plazo. Si la búsqueda no responde, las abiertas se
listan como atrasadas hasta 72 horas, con la fecha de la última lectura. Una norma que parece cambiar una
emergencia y no se entiende se avisa durante siete días. Una declaratoria no dice que ya no haya gas. La escasez de un grifo o de
una ciudad sin declaratoria no sale aquí: la cuentan la prensa y OSINERGMIN, y se registra a mano.

**Cada producto por su lado (`abasto`).** La fila `combustible:PE` lleva además combustibles líquidos, GLP, gas natural y electricidad por separado, con sus
emergencias, cómo fue cada día y las notas oficiales. Ninguna pantalla lo usa todavía. Qué mide cada cosa y qué no: [Servicios esenciales](servicios-esenciales.md).

**Medicinas.** Las existencias por establecimiento (DIGEMID) rechazan la lectura automática y no se rodean. La Contraloría sí
publica qué encontró en los pocos que visita: donde no hay nota no se sabe, y no se dice «abastecido». La regla lee el título y los
primeros 520 caracteres. Se etiquetaron a mano las 42 notas del 18 de junio al 21 de diciembre de 2026
(`python/tests/fixtures/tablero/contraloria-etiquetadas.json`): eligió 11 y acertó en 10, y no dejó fuera ninguna. El error es una
nota sobre insumos para reparar equipos. Se ajustó con esas mismas notas y no se midió con otras.

**Zonas sin comida.** Nadie las publica: ni el INDECI, ni el MIDIS, ni el Programa Mundial de Alimentos en abierto. Lo más cercano que se lee cada día
es a dónde va la ayuda (`ext_alimentos`): los lugares que nombran las notas del PAE, el INDECI y el MIDIS sobre canastas, víveres, raciones o donaciones de
alimentos para los afectados, en 30 días. **De un lugar que no figura no se sabe**: puede no necesitarla o no haberla recibido. Un anuncio cuenta igual que una entrega; el título de la nota lo dice.
La regla se midió con 174 notas de otras búsquedas y otros años que no se usaron para ajustarla, etiquetadas antes de pasarla: vio 21 de las 23 que hablan de esa ayuda y eligió 5 que no son.
La primera versión, ajustada solo con las notas de diciembre, vio 20 de 44 en su primera medición aparte y eligió 7 de más; esas 44 pasaron a las de ajuste y se apartaron otras.
En las notas del 25 de noviembre en adelante ve 29 de 30 y no elige ninguna de más; la que falta es un discurso largo que no dice dónde. Las etiquetas las puso una sola lectura.
Una frase que da un consejo no cuenta: una nota del INDECI del 10 de noviembre recomendaba «llevar agua» y «alimentos ligeros» a la visita del papa, y la regla la tomaba por ayuda en Ucayali. Con el arreglo
no cambió ninguna otra: ni de las 174 apartadas, ni de las de ajuste, ni de las que se leen hoy.
**Por periodo** (`periodos`): cuántos lugares distintos hubo desde el 1 de noviembre, en 28 días y en 7, con hoy incluido. Se cuentan otra vez en cada uno. Las búsquedas traen solo sus últimas notas, así que las de antes
quedan en la memoria con su día y sus lugares. Sin esa memoria, o si pasaron días sin leer, el valor es un mínimo (`minimo`) y `desde` dice desde qué día se sabe.
**El lugar no se midió así.** Al leer las notas de ajuste se vieron dos errores: el distrito de quien dona en vez del que recibe (Tarapoto por Picota) y el almacén de donde sale la ayuda (Callao por Tambogrande).
El Decreto de Urgencia 022-2026 prevé 114 893 canastas para escolares de 13 distritos; las notas nombran 10 de ellos, y en Piura faltan tres por nombrar.

**Precios.** El INEI no publica la canasta básica por departamento ni por provincia. Lo más cercano es el alza anual del índice de
precios en 26 ciudades, y con ese nombre se muestra.

El alza del INEI sale una vez al mes. Para ver el salto de una semana, `midagri-precios` da el precio al por mayor en Lima de la papa blanca,
la cebolla roja, el limón, el tomate, la zanahoria y el pollo vivo, en soles por kilo. El boletín da el limón por bolsa de 45 kilos,
el tomate por cajón de 27 y la zanahoria por saco de 65: se divide entre la equivalencia de la misma fila. El cambio es contra cuatro
semanas antes o el día con boletín más cercano a tres días de ahí. La serie semanal compara con el año pasado: de octubre de 2026 en adelante
promedia los días que salieron, y antes hay una sola lectura por semana. Son precios de Lima, no de las zonas afectadas, y no reemplazan
al INEI: miden seis productos, no todo el consumo.

La búsqueda de gob.pe se pide sin el parámetro `sheet`, que su `robots.txt` no permite.

## Muertes por toda causa

Son los certificados de defunción de cualquier causa. **No son muertes por lluvias**: de enero a mayo de 2017 solo 44
certificados nombran una causa de ese tipo, y el INDECI contó 162. Por eso cada cambio dice «causa del cambio no establecida»
(la de cada muerte sí está en su certificado), no hay nivel ni color, y no se mezclan con «Impacto humano» ni con las muertes
por dengue, que siguen saliendo del CDC y ya están dentro de este total.

**De dónde salen.** El Minsa publica el archivo del SINADEF en datos abiertos, y sus servidores solo le responden a un equipo en
el Perú. Cada noche a las 21:00 el [recolector del Perú](../servidor-peru.md) lo baja, cuenta sus líneas por mes y departamento
(`enso/sinadef.py`) y sube los totales a la rama pública `data-peru`. **El archivo trae una línea por persona fallecida**, con su
edad, su distrito y sus causas: se cuenta mientras baja, no se guarda en ese equipo y ningún texto suyo sale de ahí. Solo salen los
totales, con los nombres de los 25 departamentos, «SIN REGISTRO», «EXTRANJERO» y, para cualquier otra cosa que diga esa columna,
«OTRO LUGAR».

A las 07:00 el tablero tiene la cuenta de la noche anterior, que llega hasta la víspera de esa noche: es un dato de hace dos
días. Si el equipo no trabaja o no puede contar, sigue la lectura anterior con su fecha, a los tres días queda «atrasada» y a las
36 horas de la última cuenta la corrida diaria abre una incidencia (`relay-stale` o `relay-sinadef-missing`).

El departamento es donde ocurrió la muerte, no donde vivía la persona. El último día es el último con al menos la décima parte
de las muertes de un día promedio: una fecha mal escrita, del año que viene, no lo mueve y no se cuenta.

**Su `robots.txt`.** Leído desde el Perú el 25 de diciembre de 2026, dice `User-agent: *` y `Disallow: /`. El recolector pide el
archivo igual, una vez por noche: en los servidores de entidades públicas del Perú el `robots.txt` no decide, por decisión del
propietario del 26 de octubre, que repitió ese día para este archivo ([servidor-peru](../servidor-peru.md)). Un 403 o una
verificación antirobots sí es un «no».

**El archivo oficial.** El 25 de diciembre de 2026 se contó en un equipo en el Perú, sin guardar ninguna línea. Es un ZIP de 690
226 290 bytes sin comprimir, con fecha del 24 de diciembre a las 08:00 de Lima, y trae una tabla de 37 columnas separadas por
comas y su diccionario. Tiene 1 628 318 muertes, todas con fecha, hasta el 23 de diciembre, y todas de certificados «generales»,
en línea o en papel: no trae muertes fetales. De enero de 2024 a diciembre de 2026 coincide mes por mes, en cada departamento,
con la cuenta que publica un sitio independiente sobre el mismo archivo. Con la oficial se armaron las respuestas de prueba,
desde enero de 2023.

Se cuenta mientras baja. En un ensayo con un archivo del mismo tamaño, servido desde el propio equipo, bajarlo y contarlo tomó 8
segundos y 8 MB de memoria.

**Qué no se sabe todavía.**

- En 2023 el archivo tiene 128 066 muertes, 1,4 % más que las 126 339 que
  [publicó el Minsa](https://www.dge.gob.pe/Asis/indbas/2024/04%20indicadores%20basicos%202024%20-%20nivel%20nacional.pdf). No se
  sabe por qué. Ese año no entra en ninguna comparación.
- De enero a abril de 2024 el archivo da de 22 a 27 % más que [la copia de Zenodo](https://zenodo.org/records/20735474), que se
  bajó del portal en mayo de 2026 y llega al 5 de mayo de 2024. Si fueran certificados que llegaron tarde, un mes cerrado crecería
  mucho más de lo que aquí se supone. Abril, casi recién cerrado en esa copia, difiere lo mismo que enero: más parece otra forma
  de contar.

La ficha de esa copia dice también que, al consultarlo su autor el 24 de mayo de 2026, el portal anunciaba «el cierre del
SINADEF», con las defunciones «temporalmente deshabilitada hasta nuevo aviso». El archivo volvió, y puede volver a faltar.

**Qué se compara.** El último mes cerrado contra el mismo mes del año anterior. Un mes se da por cerrado cuando el archivo ya
trae siete días del siguiente, porque los certificados se registran tarde; ese margen es una suposición y falta medirla.

No se compara con el promedio de varios años, porque la forma de registrar cambió dos veces. El 14 de octubre de 2022 el Reniec
[retiró el acceso de los médicos](https://andina.pe/agencia/noticia-reniec-conoce-las-nuevas-disposiciones-para-emitir-certificado-y-acta-defuncion-914463.aspx)
y los certificados volvieron al papel: ese mes la cuenta bajó de 13 526 a 10 242. Y desde el 1 de mayo de 2024 el certificado
[pide DNI electrónico](https://rpp.pe/politica/gobierno/minsa-implementa-emision-de-certificados-de-defuncion-con-firma-digital-para-evitar-falsificaciones-noticia-1547159):
Lambayeque pasó de 233 muertes en abril a 503 en mayo. Un promedio con meses anteriores a mayo de 2024 mostraría un exceso que
puede ser solo del registro, y por eso ninguna comparación los usa.

Junto a cada cambio va lo que ese mismo cambio dio en los 12 meses anteriores. En noviembre de 2026 las muertes del país
subieron 20 %, y en esos 12 meses el cambio estuvo entre −5 % y 7 %. Madre de Dios subió 33 %, pero ya había tenido un mes
con 47 %. Algún departamento siempre llega a su mayor cambio, así que se dice cuántos fueron antes con la misma cuenta. De
mayo a octubre de 2026 fueron 2, 0, 1, 1, 2 y 5; en noviembre, 9. De enero a abril dio 0, 3, 1 y 0, pero no se cuentan: usan
meses anteriores a mayo de 2024. Son pocos meses y no son independientes: un alza del país mueve a todos a la vez.

**Cuándo no se publica.** Queda sin dato, dice por qué y no sigue la lectura anterior si:

- falta un mes que se compara, o el mes del país sale de lo creíble (8000 a 60 000 muertes);
- el archivo tiene menos de 1,5 millones de registros, más de 10 millones o 1 % menos que en la última lectura buena;
- más de una de cada mil líneas no trae una fecha que se lea, o más de 10 (o una de cada mil) entre las que llegaron desde que
  se empezó a comparar ese mes. Las que haya se dicen en el detalle;
- en uno de los dos meses que se comparan, más de 50 muertes no traen departamento, o más de 10 traen un nombre que no se
  reconoce. De enero de 2024 a noviembre de 2026 fueron de 10 a 35 y ninguna;
- algún mes de algún departamento o del país trae menos muertes que en la última lectura buena (más de 10 y más del 1 %);
- un mes que ya había terminado crece demasiado (más de 10 muertes sobre un 10 % en el país o un 25 % en un departamento), o el
  mes en curso suma por cada día cargado más de 1500 muertes en el país o diez veces las de un día en un departamento.

Si no hay una lectura buena que ya tuviera el mes cerrado, tampoco se publica cuando las muertes por día del país bajan más de
20 % o suben más de 30 % de un mes al siguiente, un departamento baja más de 20 % o sube más de 50 % además de lo que explica el
azar, o el mes en curso va 50 % más rápido que el cerrado. Se miran todos los meses que entran en alguna comparación. Si nada de
eso pasa, se publica con el evento `tablero-primera-lectura`, que se repite hasta que haya otra cuenta con que comparar.

A esa primera lectura todavía le puede faltar cerca del 30 % de un mes en el país, o más de la mitad en un departamento, y se
publicaría. Se nota después: la cuenta siguiente, ya completa, se rechaza porque trae «muchas más muertes». Si eso pasa y el archivo
nuevo está bien, hay que subir `VERSION`.

La última lectura buena se recuerda aunque haya fallas de por medio, y el mismo archivo malo se rechaza cada vez que llega. De
dónde sale cada límite y qué no atrapa está en [T53](../TRADEOFFS.md). Si el registro corrige de verdad un mes, hacia abajo o muy
hacia arriba, la fuente queda sin dato hasta que alguien suba `VERSION` en `ext_defunciones.py`: es a propósito, para que lo
mire una persona. La lectura siguiente parte de cero y pasa por los límites de la primera.

Con menos de 50 muertes en uno de los dos meses no hay porcentaje. El índice del recolector se mira cada seis horas y los totales
se piden solo si son otros. No se compara con ayer: los últimos días siempre están incompletos.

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

## Un reporte de vías con otro ya vencido

El MTC publica dos reportes al día. Si el siguiente debía estar hace más de tres horas, `mtc-vias` y `mtc-tramos` pasan a «Atrasado» en su ficha y dicen desde cuándo
falta. Sus cifras siguen a la vista hasta las 36 horas. Después, los dos mapas muestran hasta cinco días las vías cerradas del último reporte, con su fecha:
una vía cerrada no se abre porque falte un reporte (T313, T1084).

## Lo que dice el MTC de un tramo cerrado

El reporte trae el kilómetro y la causa, pero casi nunca el plazo ni la ruta alterna. Esos salen en las notas de prensa del ministerio: la del 27 de diciembre de 2026
decía que Atico-Ocoña «estará cerrada unos 15 días» y daba la ruta por Nazca. La familia `via-nota` lleva el título y el resumen de cada nota, sin cambiarles nada, cada uno en su línea. El plazo y la ruta no van en campos aparte: gob.pe corta el resumen y la ruta entera está solo en la nota, que va enlazada (T314).

Una nota sale si nombra el tramo («Atico-Ocoña» o «entre Atico y Ocoña»), si no es de antes del cierre y mientras el reporte lo dé por cerrado (T315). Gob.pe la quita de su lista en unos dos
días, así que el robot la guarda hasta 30 (T317). No lleva valor ni nivel y no entra en ningún conteo ni color: la pantalla la pide aparte con `notasMtcDe` (`notas-mtc.js`).

## Lo dicho por autoridades

El 27 de diciembre de 2026 un ministro habló de 47 huaicos entre Atico y Ocoña. Ningún reporte oficial de los que se leen cuenta huaicos y el tablero
no lo decía en ninguna parte. La familia `declaracion` lista lo que dijo o decidió una autoridad, con esta forma: ««titular» (medio). Autoridad: Ministro Arnillas». Lleva la
hora de la nota, que no es la de la declaración, y su enlace. El texto es del medio, no una cita.

No es un dato comprobado: va sin valor ni nivel, no entra en ningún conteo, color ni titular de «Afuera», y la pantalla lo pide aparte con
`declaracionesDe` (`declaraciones.js`). Mientras una pantalla no la pida, no se ve en ninguna. Sale una por tema (vías, evacuación, cifras, emergencia) y lugar, la más nueva, y hasta 15; en las
cifras, además, una por autoridad (y un conteo de muertos con más de un día de atraso frente a otro del mismo lugar ya no sale), y en las emergencias, una por asunto (eléctrica, sanitaria, pesca). El lugar es el que nombra el titular; si nombra varios
o ninguno, el país. Si el medio corrige su titular, sale el corregido.

Nombrar a una autoridad no es citarla: «56 fallecidos mientras MTC despliega rescate» no es una cifra del MTC. Una cifra sale solo si la autoridad habla en el titular («Indeci
reporta», «según el COER», «MTC: …»); lo que decide sale también con lo que hace («Fuerzas Armadas evacúan»). A veces la autoridad habla de otra cosa: en «deja 34 fallecidos y alcalde advierte que los desaparecidos superarían
el centenar», los 34 son del medio.

La primera regla acertó en unos seis de cada siete titulares: 63 de 74 (55 desde que un sismo cuenta como error) entre el 1 de octubre y el 9 de diciembre, y 25 de 29 de las lluvias de 2017 y 2023 a 2025. Fuera de
las lluvias elegía además paros, sismos y obras. Se cerró: el titular tiene que nombrar la lluvia, el huaico o la emergencia eléctrica, y la autoridad tiene que ir junto a lo
que dice o hace. Con esa regla ya cerrada se bajaron otros titulares de 2015 a 2025, con búsquedas como «Indeci lluvias» o «Gobierno
emergencia lluvias», que traen titulares fáciles. Eligió 27 y acertó en 26:

| Tema | Aciertos | Intervalo del 95 % |
|---|---|---|
| Emergencia declarada | 21 de 22 | 78 a 99 % |
| Cifras | 5 de 5 | 57 a 100 % |
| Vías y evacuaciones | Sin medir | |

El intervalo real es más ancho, porque varios cuentan el mismo decreto. Ninguno de los 27 trata de la emergencia eléctrica, que en diciembre de 2026 es más de la mitad de las
emergencias. `declaracionesDe` no entrega las de vías (tampoco los conteos de tramos) ni las de evacuaciones, aunque vayan en los datos. Etiquetó Claude, no una persona (`python/tests/fixtures/tablero/declaraciones-etiquetadas.json` y `declaraciones-otros-anios.json`). No se sabe
cuántas declaraciones deja fuera (T310). Ninguna debe ir en el titular principal de una pantalla sin un dato oficial que la respalde.

## Tamaño

La meta era 300 kB y el documento pesa cerca de 610 kB. La diferencia son los distritos cuyo aviso no es el de su provincia (519 el 24
de diciembre): sin ellos una agencia en amarillo saldría en rojo, porque la provincia lleva el nivel más alto de los suyos.
Si pasa de 1450 kB (`TOPE_BYTES`; la ingesta acepta 1536 × 1024 bytes), se quitan esos distritos de a una provincia, la de aviso más bajo
primero y solo las que hagan falta. Si no alcanza, sigue con los del aviso de quebradas y deja una fila por provincia; se dice en la fuente y se registra `tablero-recortado`. El 28 de diciembre pesó unos 960 kB y después 1,1 MB: un
tope anterior, de 900, quitó de golpe los 650 distritos.

## Memoria entre corridas

`--estado` guarda el corte de las 07:00 de Lima (para «desde ayer»), el último número de aviso, el ritmo de cada estación, la
última sala de dengue, los últimos reportes de conflictos, de vías, de salud, de muertes y del mercado y los cortes de agua abiertos. En Actions vive en la caché, que GitHub borra a los 7 días sin uso o si el repositorio pasa de su espacio.

Casi todo se vuelve a leer: la corrida siguiente tarda uno o dos minutos más y no hay «desde ayer» hasta el otro día. Lo que ninguna fuente vuelve a publicar
(`ext_respaldo.PARTES`: los reportes del COEN, los ríos y quebradas altos de cada día, las semanas y los días de las series, las normas del MINEM, las notas de la Contraloría, de alimentos y de vías, y las lagunas altas) se copia cada
seis horas a `memoria.json`, en la rama `data-tablero`. Lo hace el trabajo `memoria` de `tablero.yml`.

Una memoria sana lleva la marca `respaldo`. Sin ella, el robot pide la copia antes de leer ninguna fuente y la junta con lo leído después:

| Evento | Qué pasó | Qué hacer |
|---|---|---|
| `tablero-memoria-repuesta` | Se perdió y ya se repuso | Nada. Lo de las últimas horas antes de la pérdida puede faltar |
| `tablero-memoria-perdida` | Se perdió y la copia no llegó o está dañada. Abre la incidencia de las fuentes | Mirar `memoria.json` en `data-tablero`. Si está dañado, volver al commit anterior de esa rama; la corrida siguiente lo toma |
| `tablero-memoria-sin-copia` | Todavía no hay rama. Sale una vez | Nada, si es la primera corrida. Si no, alguien borró la rama |

Si la copia nueva trae menos de la mitad que la anterior, el trabajo lo avisa; la anterior queda en la historia de la rama. Una parte que no se entiende se sigue guardando aparte, en `danadas`: se arregla a mano y se vuelve a poner en `partes`. Una clave nueva en la memoria tiene que ir en `PARTES`
o decir en `test_tablero_respaldo.py` por qué no hace falta.

`tablero-lento.yml` baja aparte lo que no cabe en la corrida de cada hora y lo deja en otra caché, que `externo --lento` suma a
la memoria. Si una edición nueva no llega o no se entiende, esa corrida falla, el tablero sigue con la anterior y su fecha, y al
día siguiente se vuelve a intentar.

## Vigilancia

`.github/scripts/tablero-vigila.cjs` pregunta a `/api/tablero/salud` hace cuánto llegó el último documento. Pasadas 3 horas abre
una incidencia y la cierra cuando vuelve a llegar uno. Lo corren `tablero.yml` después de cada envío, que ve uno que falla, y
`watchdog.yml` cada 6 horas, que ve si `tablero.yml` dejó de correr. El mismo programa vigila aparte las tormentas
([cuándo avisa](../tormentas.md#el-reloj)).

GitHub no garantiza la hora de una corrida programada. `tablero.yml` pide cuatro turnos por hora y
`.github/scripts/tablero-turno.cjs` se salta el que llega con un envío de hace menos de 45 minutos, pero no alcanzó: entre las
06:44 UTC del 25 de diciembre y las 14:00 del 28 llegaron 13 corridas en 79 horas, una cada 6. Por eso la pide también el reloj
de n8n ([n8n](../n8n.md#reloj-del-tablero)); los turnos de GitHub quedan como respaldo. Mientras ese flujo no esté activo, los
datos externos pueden tener de 4 a 8 horas, y la pantalla dice la hora de cada uno.

En paralelo hay otro reloj en Cloudflare: uno cubre al otro ([cómo funciona](reloj-respaldo.md)).

Cada 15 minutos lo lee Google Cloud, cuando está instalado, y todo lo anterior queda de respaldo ([cómo se reparten](nube.md)).

Cada corrida lleva además un trabajo que no es del tablero, `pronostico`: compara la fecha de los pronósticos de 24 horas del SENAMHI
con la del sitio y, si falta uno, pide una publicación ([operaciones](../operaciones.md)). No espera a `turno`, y es el único del flujo
con permiso para pedir corridas.

### Fuentes atrasadas

Un plazo (`max_horas`) dice hasta cuándo vale un dato. El ritmo (`RITMOS`, en `ext_ritmo.py`) dice cuándo debía llegar el
siguiente. Ampliar un plazo para que una fuente parezca al día está prohibido: escondería el atraso. Cada atraso tiene una causa,
que la pantalla dice debajo del nombre de la fuente:

| Causa | Cómo se sabe | Qué hacer |
|---|---|---|
| Un paso nuestro | La página ya enlaza una edición que no se bajó, o falta lo que trae nuestro equipo | Revisar esa corrida |
| No se pudo leer | La fuente falló, cambió de dirección o de formato, o publicó a medias | Abrir el enlace y ver «Cambios de formato». Un bloqueo no se evade |
| La institución | Su página respondió, se leyó y no trae nada más nuevo | Esperar. Abrir el enlace por si publica en otra página, que el lector no puede ver |
| Venció después de leerla | La pantalla lo calcula con la hora de mirar | Nada si el robot corre; si lleva más de 3 horas callado, la ventana lo dice |

| Fuente | El siguiente debía estar | De dónde sale |
|---|---|---|
| Quebradas y sus cuatro capas | A la 1 de la tarde del día siguiente | El aviso rige 24 horas desde la 1 de la tarde |
| MTC | Después del reporte de la noche, a las 8:00; después del de la mañana, a medianoche | El de la mañana subió del 23 al 26 de diciembre entre las 7:05 y las 7:35, y el del 27, a las 20:09; el de la noche del 27 llegó a la tabla del equipo a las 22:37 |
| INEI, precios | 35 días después de cerrar el mes anterior | Sale el primer día de cada mes; el margen es por los feriados. No se midió con ediciones anteriores |
| CDC, tres boletines | 19 días después de cerrar la semana anterior | Las semanas 44 a 46 tardaron 10 u 11 días y la 48, 12. La 47 de diarreas nunca salió |
| CDC, dengue | 12 días después de cerrar la semana anterior | La semana 49 cerró el 12 de diciembre y salió el 22 |
| MIDAGRI | Dos días hábiles después del día hábil siguiente, sin contar feriados nacionales | Sale de lunes a viernes |
| Defensoría | 62 días después de cerrar el mes anterior | Sale durante el mes siguiente |
| Defunciones | Dos noches | Lo cuenta nuestro equipo cada noche |

Las demás se consultan en cada corrida o anuncian su propia fecha: solo tienen plazo. Una lista de hechos (protestas, tramos, cortes) puede
pasar días sin ninguno nuevo y eso no es un atraso. Los días no laborables que el Gobierno agrega cada
año no están en el calendario, así que en ellos el aviso puede adelantarse un día.

`.github/scripts/tablero-fuentes.cjs` mantiene **una** incidencia con todas las que faltan, por causa. Entra una fuente cuando pasa
su hora más un cuarto de su periodo (3 horas como mínimo), cuando falla 3 horas seguidas, o a las 30 horas si espera la bajada
diaria de `tablero-lento.yml`. Solo comenta cuando se suma una, y se cierra cuando no queda ninguna.

La misma incidencia nombra primero los **números grandes que salen «s/d»**. Los calcula `.github/scripts/tablero-numeros.mjs` en cada corrida,
con el código de la página: una fuente puede llegar bien y su número quedar vacío porque cambió un nombre.

Un plazo tampoco puede ser menor que nuestra vuelta: lo que ya tiene de viejo el dato al publicarse, más el reloj y la corrida.
`test_tablero_plazos.py` lo compara con el reloj para todas las fuentes.

## Eventos

Cada corrida los deja en su resumen y ninguno abre un issue por sí solo (lo hace un atraso, arriba): una fuente que falla una hora y vuelve a la siguiente abriría y
cerraría uno cada vez. La pantalla ya muestra el motivo de cada hueco.

| Código | Significado | Qué hacer |
|---|---|---|
| `tablero-fuente-caida` | La fuente no respondió, bloqueó el pedido o cambió de formato | Leer el motivo; si dura un día, abrir la fuente a mano |
| `tablero-edicion-pendiente` | La página ya enlaza una edición que `tablero-lento.yml` todavía no bajó | Nada el primer día; si sigue, mirar esa corrida |
| `tablero-lector-roto` | El lector falló con un error que nadie previó. Si la fuente es `serie`, falló la historia y el documento salió sin ella | Es un error del código: guardar la respuesta y agregar el caso a las pruebas |
| `tablero-fila-ilegible` | Una o pocas filas no se leen y las demás sí (hasta 5 %) | Nada, salvo que crezca |
| `tablero-luz-por-copia` | OSINERGMIN no respondió o cambió de forma, y los cortes de luz salieron de la copia del flujo `n8n/cortes-luz`. El sitio lo dice con su hora | Si se repite, leer el motivo: si cambió de forma, corregir `ext_luz_directo.py` |
| `tablero-lagunas-por-memoria` | El INAIGEM no respondió o cambió de forma, y se muestran las lagunas que estaban altas, con su hora, hasta 72 horas. El motivo va entre corchetes | Si se repite, leer el motivo: si cambió de forma o de colores, corregir `ext_lagunas.py`; si no respondió, abrir su visor |
| `tablero-laguna-nueva` | El INAIGEM vigila una laguna que el Tablero no conoce, y no se muestra | Agregarla en `ext_lagunas.py`, con su distrito |
| `tablero-historia-no-cuadra` | Una lectura que debía completar la historia difiere más de 10 % de lo ya leído: no se usa, y pueden faltar semanas del año anterior | Comparar el libro del Observatorio con la sala diaria: si el CDC corrigió sus casos, revisar cuál vale; si cambió el formato, corregir `tools.lepto_cierre` |
| `tablero-lista-atrasada` | La fuente respondió, pero su último reporte es viejo: sus hechos no se listan | Nada; si dura varios días, mirar si la fuente dejó de publicar |
| `tablero-fenomeno-nuevo` | El SENAMHI usa un tipo de aviso sin clasificar; se cuenta como lluvia | Clasificarlo en `ext_senamhi.py` |
| `tablero-reemplazo-sin-ver` | El SENAMHI reemplazó el mapa de hoy de un aviso de lluvia y el aviso nuevo no se ve; el viejo sigue contando | Mirar en la página de avisos del SENAMHI cuál lo reemplazó y por qué no se leyó. Puede haber un nivel de más |
| `tablero-avisos-sin-contar` | Falta leer algún aviso de lluvia de la temporada, y la cuenta desde noviembre no se actualiza. Los avisos de hoy no cambian | Nada, si baja en cada corrida: lee 10 por vez. Si nombra siempre el mismo aviso, su mapa no se lee: agregarlo a mano en `avisos-lluvia-referencia.json` |
| `tablero-coen-incompleto` | Se perdió la memoria y faltan reportes del COEN de esta temporada que ya no están en la rama: los daños por lluvias y huaicos bajaron | Restaurar la memoria del robot, o agregar lo de esos días a `emergencias-noviembre.json` |
| `tablero-distrito-desconocido` | Un distrito de la capa no tiene código del INEI con ese nombre | Agregar el nombre a la tabla de lugares |
| `tablero-primera-lectura` | Las muertes se publicaron sin una lectura anterior con que compararlas: es la primera, se perdió la memoria o subió `VERSION` | Mirar que los dos meses que se comparan sean creíbles. Si la siguiente se rechaza porque trae «muchas más muertes», a esta le faltaban: subir `VERSION`. Si se repite, la memoria no se está guardando |
| `tablero-recortado` | El documento pasaba de 1450 kB y algunas provincias quedaron sin el detalle por distrito | Nada, si fue un día con avisos en todo el país |

## Cambios de formato

`python -m tools.deriva_tablero` aplica cada cambio conocido (una clave renombrada, otra escala, coma decimal, hora sin zona, capa
vacía, archivo cortado) a cada respuesta archivada. Falla si un indicador vigente cambia de valor sin que nada avise. No puede
ver un cambio que caiga dentro de la misma escala, por ejemplo que el SENAMHI invierta 2 y 3. La lista de dengue por distrito
tiene el suyo, `tools.deriva_dengue` ([qué prueba](dengue.md#si-la-fuente-cambia-y-sigue-cuadrando)).
