# 2026-12-29 · Datos sanitarios del CDC y de incidentes, en un solo flujo de n8n

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Quien aporta los datos pidió reunir en un flujo de n8n lo que un handover hacía con varios programas en su equipo: dengue y leptospirosis del CDC, y títulos de incidentes en establecimientos. ENSO ya lee la sala diaria del país, el dengue por distrito y semana, y las camas | Sin prueba: lectura de `ext_diaria.py`, `den_sala.py`, `ext_camas.py` y `ext_contraloria.py` |
| R1 | Las mismas tablas y columnas del handover, una vez por corte, sin dar los conteos de 1 a 4 personas (T76); sin navegador, sin claves y sin tocar `main`. Fuera: las camas, que ENSO ya lee cada hora | `datos-sanitarios.test.mjs` |
| R2 | La sala contesta por un canal HTTP que un nodo de n8n puede usar. Una sesión da todas las tablas de un lugar en un segundo. El corte del 28 de diciembre: 207 064 casos de dengue y 24 810 de leptospirosis, iguales a los del handover | Lectura real, comparada fila por fila con las tablas del handover |
| R3 | Bajar 1031 Excel, como el handover, o leer las tablas por el canal de la página. Elegida la segunda: no necesita navegador y completó las 144 que faltaban. Las filas van a una rama de datos, como agua y luz | `datos-sanitarios.test.mjs` |
| R4 | Ocho objeciones abajo | Las de cada una |
| R5 | `n8n/datos-sanitarios.mjs`, `n8n/lib/salud-*.js`, `n8n/nodes/salud-*`, la foto en `data/tablero/sanitario-2026-12-28/` y las notas | `datos-sanitarios.test.mjs` |
| R6 | Primero, trece fallas puestas a propósito. Cuatro no las veía ninguna prueba: una semana de más, una provincia leída a medias y repetida, un incidente que salía como verificado y un conteo chico cambiado. Se reforzaron las pruebas y ahora se ven todas. La revisión automática del PR halló otras cinco, todas ciertas: un año sin fallecidos detenía la lectura, una lectura a medias pisaba el detalle completo, las edades de un departamento dejaban fuera a sus provincias, el cierre de año perdía cortes si las dos enfermedades cambian en días distintos, y los confirmados por distrito no se comprobaban. Una segunda vuelta halló otras cinco: un cambio de la sala dejaba vacía una tabla de provincia sin avisar, un bloqueo de Contraloría o SUSALUD no se avisaba, el filtro de incidentes no veía «centros de salud», la marca `****` salía en el nombre del distrito y la foto de camas no decía la sobredemanda. Corregidas, con una prueba para cada una del flujo. En la última vuelta salió que «falta de medicamentos» no entraba como candidato y que confirmados y probables por edad no se sumaban: también corregido. Al sumar el tapado, quince fallas más puestas a propósito, todas vistas | `datos-sanitarios.test.mjs` |
| R7 | El archivo que se importa, en n8n 2.44.4 con CDC (cifras inventadas) y GitHub falsos: crea la rama, repite sin novedades, falla al publicar, recibe un corte nuevo y uno que no cuadra | `n8n/test/e2e-sanitarios.mjs` |
| R8 | Sin verificar: una corrida entera en un n8n real con la credencial de GitHub, y que el CDC responda desde AWS. Falta la revisión de quien no lo escribió | Sin prueba: informe |

## Decision red team

Alternativas: seguir con los Excel desde un equipo con navegador; o un flujo por enfermedad y otro para incidentes.

1. El CDC cambia un nombre de columna y la tabla sale en cero. Fixed: cada columna se exige por su nombre y un valor que no es un conteo detiene la lectura (`un cambio de la sala falla con su nombre y no se lee como cero`).
2. La sesión se corta a mitad de una provincia y sus filas salen dos veces. Fixed: se borra lo que quedó a medias y se pide entera (`si la sesión se cae sigue donde quedó, y lo que no llega queda anotado`). Si aun así falta algo, el detalle publicado no se toca (`una lectura a medias no pisa el detalle completo ya publicado`).
3. El recorrido son más de mil pedidos y carga al CDC en cada corrida. Fixed: solo se hace con un corte nuevo, uno por día hábil; las otras corridas leen la fecha (`mismo-corte`, en `n8n/test/e2e-sanitarios.mjs`). Trade-off T395: si falta una sola provincia, la corrida siguiente vuelve a leer todo.
4. Dos distritos con el mismo nombre se confunden. Fixed: el ubigeo se busca con departamento y provincia, y queda vacío si no se halla (`el ubigeo separa a los distritos con el mismo nombre y no adivina`).
5. En enero la sala empieza de cero y se pierde el año. Fixed: el último corte queda en `cierre-AAAA/enfermedad/` (`al cambiar el año, el último corte del anterior queda en su carpeta`).
6. Los conteos de 1 a 4 personas por distrito, sexo o edad salían completos, y T76 manda ocultarlos. Fixed: quien administra el tablero confirmó la regla el 29 de diciembre; se tapan al escribir (`ningún archivo da un conteo de 1 a 4 personas, y lo tapado se distingue de lo que falta`). Trade-off T396.
7. DIGEMID rechaza la lectura automática, y las alertas del handover las había leído un programa. Fixed: se quitaron de la foto y el flujo no le pide nada (`los incidentes salen por revisar, sin repetirse y sin rodear un bloqueo`). Gap: esas alertas no llegan hasta que las baje una persona.

8. Una cifra tapada se saca restando: total menos hermanas, confirmados más probables, o semanas contra edades. Fixed: se tapan otras hasta que ninguna se pueda despejar, y otra cuenta, escrita aparte, lo comprueba con los CSV ya escritos (`lo tapado no se saca restando, ni cruzando dos tablas` y `la foto del 28 de diciembre cumple lo mismo, también en las camas`). Gap: no se compara un corte con otro.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T395 | 2026-12-29 | Si falta una provincia, se vuelve a leer la enfermedad entera | Unos diez minutos y cerca de dos mil pedidos más ese día | Guardar lo leído entre corridas pide otra tabla y otra forma de fallar. En la lectura real no faltó ninguna | Si pasa más de una vez por semana |
| T397 | 2026-12-29 | Si falta una sola provincia, no se reemplaza ninguna tabla de detalle | Ese día el detalle por provincia queda en el corte anterior, aunque se leyeran las demás | Mezclar cortes en un archivo confunde más que un día de atraso, y `corte_detalle` lo dice. La corrida termina con aviso | Si una provincia falla varios días seguidos |
| T396 | 2026-12-29 | Cumplir T76 también aquí: de 1 a 4 personas no se da el número, y se tapan otras cifras para que no se deduzca. Quien aporta los datos pidió publicarlos completos; decidió quien administra el tablero | En el corte del 28 se tapan 2 506 cifras mayores además de las chicas, casi todas de semana, edad y sexo por provincia. En 16 departamentos o totales no se ve cuánto es confirmado y cuánto probable | Los conteos completos siguen en la página del CDC, y los totales de casos casi no se tocan. Tapar menos dejaría despejar alguna | Si quien administra el tablero cambia T76 |
