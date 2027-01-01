# «Cómo se conecta»: cómo se mantiene al día sola

Nada de lo que corre a diario puede depender de una persona, de una computadora propia ni de una sesión abierta. Cada etapa deja un archivo; la siguiente lee el
último bueno. Lo que no pasa su revisión no reemplaza a nada.

## Las etapas

| Etapa | Cada cuánto | Qué deja | Quién la hizo y la mantiene | Si falla |
|---|---|---|---|---|
| 1. Leer: llegadas, origen y precios (SIEA), vías (MTC), diésel (OSINERGMIN), temperatura y lluvia | A diario. La lectura pide otra vez las últimas cinco semanas | Filas `serie, lugar, fecha → valor` | Datos (`datos_*.py`) y Agricultura (`cultivos_*.py`) | Dice la fuente, el campo o el nombre que cambió, y no entrega nada a medias |
| 2. Juntar con la historia | Después de cada lectura | Los archivos de la historia y `revisiones.csv`, con lo que la fuente corrigió | Integración (`refresco.py`) | Una serie que falta, otra unidad o media historia reescrita detienen la junta: sigue lo de ayer |
| 3. Pronosticar | El lunes, antes de que exista un precio de la semana. Los demás días solo se compara con lo que va pasando | El pronóstico y su sello, que no se reescribe | Modelos (`pronostico_sello.py`) | Sin sello no hay pronóstico nuevo. El anterior vale 14 días y después se retira solo |
| 4. Corregir y reentrenar | El ancho, cada lunes, con lo que de verdad pasó. Los modelos, cada semana | El modelo que compite y su nota | Modelos | Sigue el que estaba |
| 5. Decidir cuál publica | Después de la 4 | `firma.json`, con fecha de término | Validación (`tools/cadenas_valida.py`) | Sin firma al día, el alimento sale «Sin pronóstico» |
| 6. Volver a medir los vínculos | Cada tres meses, o cuando haya episodios nuevos | `efectos.json`, con las mismas pruebas de la primera vez | Efectos | Un vínculo que deja de pasar baja de palabra o sale solo. Ninguno sube solo |
| 7. Armar y revisar el documento | Después de la 2, la 3 o la 6 | `cadenas.json` | Integración (`documento.py`, `documento.js`) | No se reemplaza el anterior |
| 8. Publicar | Si cambió | La rama `data-cadenas`, de donde lo toma la página sin publicar el sitio entero, como «Alimentos» | Integración | La página sirve el último bueno, y su fecha está a la vista |
| 9. Dibujar | Al abrir | La pantalla | Diseño | Un nodo vencido (`maxDias`) no se dibuja como de hoy |
| 10. Vigilar | Cada seis horas | Un aviso al equipo, con la causa, desde cuándo y quién actúa | Integración (`watchdog.yml`) | El aviso es para el equipo. Quien mira la pantalla ve la fecha del dato, no el problema |

## Cuándo un modelo nuevo reemplaza al que está

1. Compite con el que está y con repetir el último precio, en las mismas semanas: las últimas que **ninguno** usó para ajustarse.
2. Entra si no falla más que el que está, si su rango contiene lo que promete y si sigue sin perder en las semanas de crisis.
3. Si empatan, se queda el que está: cambiar también cuesta.
4. Los dos quedan anotados, también el que perdió, con sus notas y su fecha. Volver atrás es elegir el anterior de la lista.

## Cada enero

Los pesos del índice del mayorista no siguen al año solo: 2027 conserva los de 2025 y la escala de 2026, para que la emergencia no entre en los pesos y para que un
pronóstico de diciembre y su resultado de enero estén en los mismos soles. Un cambio de pesos es una decisión con fecha, no algo que pasa a medianoche. Una prueba
compara el 31 de diciembre con el 1 de enero: el mismo precio da el mismo índice.

El crecimiento de lo que llega (`origenes.CALMA`) también se revisa en enero: sus 52 semanas terminan el 28 de junio de 2026, antes de la emergencia, y solo se corren cuando haya
un año tranquilo después.

## Cómo se prueba que sigue funcionando

* **Repetir el pasado.** Cada lunes de 2025 y 2026, la cadena entera con solo lo que se sabía ese día (`publicado`). Tiene que salir un documento que pase la revisión, con el mismo
  pronóstico que daría hoy para esa fecha y sin mirar nada posterior.
* **Romper cada fuente.** No responde; responde vacío; responde tarde; cambia el nombre de un campo, de una variedad o de una provincia; cambia de unidad; trae ceros donde
  no hubo reporte; repite el día anterior; reescribe meses; trae una fecha de mañana. En cada caso: sigue lo último bueno, y el aviso dice qué pasó.
* **Faltar una semana.** El robot no corre de tres a diez días, y después se pone al día solo.
* **Cambiar de año.** Semana 53, 1 de enero, y el 29 de febrero en lo usual de otros años.

## Lo que no se puede automatizar

* **Los bloqueos con fecha de la Defensoría** terminan en agosto de 2026. Sirven para medir el pasado. El día a día usa el reporte del MTC.
* **El archivo de Provías** solo responde desde el Perú: se baja una vez, para la historia. Nada programado lo pide.
* **Llamar causa a un vínculo nuevo.** Las pruebas corren solas; la palabra `efecto` pide además una revisión hecha por quien no lo midió.
* **Un nombre nuevo en la fuente** (una variedad, una provincia) se detiene y se decide.

## Lo que se paga

* La página muestra un dato de ayer antes que uno de hoy sin revisar.
* Cada lectura pide cinco semanas aunque solo cambie un día: es como nos enteramos de las correcciones.
* El pronóstico no cambia entre lunes aunque el precio salte. Ese salto se muestra al lado, y si se salió del rango, el pronóstico se retira ese mismo día.
