# «Ruta de los alimentos»: cómo se mantiene al día sola

Cada tres horas corre una ronda entera (`python -m tools.cadenas_refresca`, desde `.github/workflows/cadenas-datos.yml`): pregunta a cada fuente si trae algo nuevo, lee solo eso, lo
junta, sella el pronóstico si es lunes y deja el documento. Con las fuentes de verdad, la del 1 de enero de 2027 tardó 41 segundos; sin nada nuevo, 21. La primera lee ocho años.

Nada de lo que corre a diario puede depender de una persona, de una computadora propia ni de una sesión abierta. Hoy hay una excepción: el diésel llega de `data-combustibles`, que
se llena desde la computadora de un colaborador. Si se detiene, la pantalla sigue con el último precio y su fecha, y a los 14 días la ronda avisa al equipo. Cada etapa deja un archivo; la siguiente lee el
último bueno. Lo que no pasa su revisión no reemplaza a nada.

El documento se arma de partes, y cada una sale sola si la revisión la rechaza: las demás siguen al día. Vale también para las que vienen con el código (`partes/`). Su renglón del estado dice qué
regla rompió; el de una que viene con el código va en «Documento de la pantalla». Si la que dejó la ronda no pasa y la del código sí, va la del código.

## Las etapas

| Etapa | Cada cuánto | Qué deja | Quién la hizo y la mantiene | Si falla |
|---|---|---|---|---|
| 1. Leer: llegadas, origen y precios (SIEA, y si calla el reporte diario del MIDAGRI), vías (MTC), diésel (OSINERGMIN), temperatura y lluvia | A diario. La lectura pide otra vez las últimas cinco semanas | Filas `serie, lugar, fecha → valor` | Datos (`datos_*.py`) y Agricultura (`cultivos_*.py`) | Dice la fuente, el campo o el nombre que cambió, y no entrega nada a medias |
| 2. Juntar con la historia | Después de cada lectura | Los archivos de la historia y `revisiones.csv`, con lo que la fuente corrigió | Integración (`refresco.py`) | Una serie que falta, otra unidad o media historia reescrita detienen la junta: sigue lo de ayer |
| 3. Pronosticar | El lunes, antes de que exista un precio de la semana. Los demás días solo se compara con lo que va pasando | El pronóstico y su sello, que no se reescribe. Aparte, el de lo básico por departamento | Modelos (`pronostico_sello.py`, `pronostico_canasta_sello.py`) | Sin sello no hay pronóstico nuevo. El anterior vale 14 días y después se retira solo; el de lo básico, hasta el martes que sigue. Si falla uno de los dos, el otro sale, y el que falló se intenta en cada ronda hasta el martes |
| 4. Corregir y reentrenar | El ancho, cada lunes, con lo que de verdad pasó. Los modelos, cada semana | El modelo que compite y su nota. En su propio trabajo (`cadenas-aspirantes.yml`), `sellos-aspirantes/<lunes>.json`: lo que dicen los que todavía no salen | Modelos | Sigue el que estaba |
| 5. Decidir cuál publica | Después de la 4 | `firma.json`, con fecha de término | Validación (`tools/cadenas_valida.py`) | Sin firma al día, el alimento sale «Sin pronóstico» |
| 6. Volver a medir los vínculos | Cada tres meses, o cuando haya episodios nuevos | `efectos.json`, con las mismas pruebas de la primera vez | Efectos | Un vínculo que deja de pasar baja de palabra o sale solo. Ninguno sube solo |
| 7. Armar y revisar el documento | Después de la 2, la 3 o la 6 | `cadenas.json` | Integración (`documento.py`, `documento.js`) | No se reemplaza el anterior |
| 8. Publicar | Si cambió | La rama `data-cadenas`, de donde lo toma la página sin publicar el sitio entero, como «Alimentos» | Integración | La página sirve el último bueno, y su fecha está a la vista |
| 9. Dibujar | Al abrir | La pantalla | Diseño | Un nodo vencido (`maxDias`) no se dibuja como de hoy |
| 10. Vigilar | Cada seis horas | Un aviso al equipo, con la causa, desde cuándo y quién actúa | Integración (`watchdog.yml`) | El aviso es para el equipo. Quien mira la pantalla ve la fecha del dato, no el problema |

## Cuándo un modelo nuevo reemplaza al que está

**Volver a ajustar el mismo método** con los datos del lunes no pide permiso: es lo que hace la ronda. **Un método nuevo** sí, y Validación puso la regla (nota 16 de sus veredictos):

1. Compite con el que está en semanas **selladas**: las que se guardaron antes de saberse el precio. Una semana de antes ya la conocía quien hizo el nuevo.
2. Entra a partir de 26 semanas selladas y se mira cada 13, con todas las semanas compartidas. Su ventaja tiene que tener un intervalo sin el cero: de 99 % hasta la semana 39 y de 95 %
   desde la 52.
3. Si empatan, se queda el que está: cambiar también cuesta. Con «no fue peor en las últimas 26 semanas», dos modelos iguales se cambiarían 2,3 veces al año.
4. Los dos quedan anotados, también el que perdió, con sus notas y su fecha. Volver atrás es elegir el anterior de la lista.

**Un pronóstico se retira** si su rango de 80 % contuvo menos de 65 de cada 100 en 26 semanas, o menos de 50 en 8. Con «menos de 65 en 8 semanas» se retiraría uno bueno en 43 de cada
100 años. Lo que cuesta la regla: uno 10 % mejor entra en medio año solo entre 15 y 46 veces de cada 100.

## Cada enero

Los pesos del índice del mayorista no siguen al año solo: 2027 conserva los de 2025 y la escala de 2026, para que la emergencia no entre en los pesos y para que un
pronóstico de diciembre y su resultado de enero estén en los mismos soles. Un cambio de pesos es una decisión con fecha, no algo que pasa a medianoche. Una prueba
compara el 31 de diciembre con el 1 de enero: el mismo precio da el mismo índice.

El crecimiento de lo que llega se vuelve a calcular cada semana y no lleva ninguna fecha escrita: tiene un piso que aguanta una emergencia larga. Lo que sí la lleva es cuánto se mueve
cada alimento en épocas tranquilas (`origenes.CALMA`, 28 de junio de 2026): se corre cuando haya un año tranquilo después.

## Cómo se prueba que sigue funcionando

* **Repetir el pasado.** Cada lunes de 2025 y 2026, la cadena entera con solo lo que se sabía ese día (`publicado`). Tiene que salir un documento que pase la revisión, con el mismo
  pronóstico que daría hoy para esa fecha y sin mirar nada posterior.
* **Romper cada fuente.** No responde; responde vacío; responde tarde; cambia el nombre de un campo, de una variedad o de una provincia; cambia de unidad; trae ceros donde
  no hubo reporte; repite el día anterior; reescribe meses; trae una fecha de mañana. En cada caso: sigue lo último bueno, y el aviso dice qué pasó.
* **Faltar una semana.** El robot no corre de tres a diez días, y después se pone al día solo.
* **Cambiar de año.** Semana 53, 1 de enero, y el 29 de febrero en lo usual de otros años.
* **Adelantar el calendario.** `python -m tools.cadenas_futuro --rama RAMA --sale CARPETA --fechas 2027-03-01,2027-08-16,2028-02-01` corre la ronda de verdad en fechas que no han llegado, con lo de
  hace 364 días como si fuera nuevo. Termina con 1 si algo se detuvo, y dice qué y en qué fecha. Conviene correrla cuando entra un lugar, un alimento o una regla. El 1 de enero de 2027 encontró dos
  fallas: una provincia sin temperatura detenía la página entera, y en agosto la lista del calor se quedaba sin el verano de 1997.

## Si algo falla

`estado.json` dice por cada fuente la causa, desde cuándo y quién actúa. El aviso al equipo sale si pasa un día.

| Calla | Qué sigue en la página | Qué se detiene | Qué hacer |
|---|---|---|---|
| El SIEA | El último precio y las toneladas de cada día, del reporte diario del MIDAGRI (`siea-reemplazo` en el estado). Uno de cada cinco reportes sale con un día o más de atraso | Las semanas, lo de cada región, el precio en el puesto y el pronóstico nuevo | Si dice «no responde», esperar. Si dice «cambió la forma», corregir `datos_siea.py`: el reemplazo da tiempo, no lo arregla |
| El SIEA y el reporte | Lo último de los dos, con su fecha | Todo lo del mercado | Lo mismo. Son dos sitios del mismo ministerio: pueden caer juntos |
| El BCRP | El índice de precios, del INEI | La cosecha de limón | Nada: se vuelve a preguntar en cada ronda |
| Nadie, pero el estado dice «se retuvo: trae 3 datos y antes 4» | Lo que ya se tenía | Esa fuente | Si la fuente se cortó, nada: espera a que vuelva entera. Si el equipo cambió a propósito lo que se guarda de ella, borrar `partes/<fuente>.json` en la rama `data-cadenas`: se vuelve a leer a las pocas horas, y enseguida si se quita también su `falla` de `estado.json` |

`siea-reemplazo` con `enEspera` no es una falla: no hizo falta preguntarle.

## Lo que no se puede automatizar

* **Los bloqueos con fecha de la Defensoría** terminan en agosto de 2026. Sirven para medir el pasado. El día a día usa el reporte del MTC.
* **El archivo de Provías** solo responde desde el Perú: se baja una vez, para la historia. Nada programado lo pide.
* **Llamar causa a un vínculo nuevo.** Las pruebas corren solas; la palabra `efecto` pide además una revisión hecha por quien no lo midió.
* **Un nombre nuevo en la fuente** (una variedad, una provincia) se detiene y se decide.
* **Cuándo terminó la emergencia.** Cuánto suele moverse lo que llega se mide con semanas hasta el 28 de junio de 2026 (`CALMA`, en `origenes.py`): con los meses de la emergencia adentro, lo raro deja de verse. Cuando termine, se decide desde qué semana vuelve a contar. Mientras nadie lo decida la página sigue bien, con una vara que no aprende.

## Lo que se paga

* La página muestra un dato de ayer antes que uno de hoy sin revisar.
* Cada lectura pide cinco semanas aunque solo cambie un día: es como nos enteramos de las correcciones.
* El pronóstico no cambia entre lunes aunque el precio salte. Ese salto se muestra al lado, y si se salió del rango, el pronóstico se retira ese mismo día.
