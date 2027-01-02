# Vías: bloqueos por protestas y cortes por lluvias

## `via-bloqueos.csv.gz`

* **Serie:** `via.bloqueos`, cuántos bloqueos de una vía de tierra registró la Defensoría del Pueblo ese día. Por departamento y en el país, todos los días. Por provincia, solo los días con bloqueo.
* **Fuente:** reportes mensuales de conflictos sociales, n.° 179 a 270, cuadro «Acciones colectivas de protesta registradas» (https://www.defensoria.gob.pe/areas_tematicas/paz-social-y-prevencion-de-conflictos/). Documento público; la página no declara licencia, se cita la fuente.
* **Años:** 1 de enero de 2019 a 31 de agosto de 2026, sin meses faltantes. **Desde septiembre de 2026 no hay:** el reporte cambió de forma y ya no trae la lista con fechas.
* **Cuántos:** 22 173 protestas leídas, todas las filas con fecha. 2 079 bloquearon una vía de tierra. Quedan fuera los de ríos, trenes y entradas a entidades o empresas.
* **Un cero quiere decir «la Defensoría no registró ninguno»**, no «no hubo». Contraste con el MTC, enero a agosto de 2026: de 35 días-departamento en que una manifestación cortó una vía nacional, la Defensoría tiene 23, con un día de margen. Se le escapa cerca de un tercio. Casi todos los suyos son en vías que el MTC no lista.
* **Lugar:** en 1 de cada 3 solo se sabe el departamento. En 6 de los 2 079 ni eso, y están solo en `PE`.
* **Desde cuándo se supo:** fecha en que el servidor recibió cada PDF, o 25 días después de cerrar el mes si el PDF se volvió a subir mucho después (8 reportes: diciembre de 2019 a mayo de 2020, marzo de 2024 y mayo de 2026). Lo usual es 13 días después del mes. **Para un pronóstico semanal llega tarde:** sirve para medir efectos, no para avisar.
* **No dice cuánto duró ni cuántos carriles cerró.** «Bloqueo» a secas aparece desde 2024 y se cuenta igual.

## `via-estado.csv.gz`

Cuántas vías tenía interrumpidas o restringidas cada departamento el día del reporte. El origen es siempre el COE del MTC; cambia quién lo publicó.

| Serie | Quién la publicó | Cuándo hay |
|---|---|---|
| `via.interrumpidas.coen`, `via.restringidas.coen` | INDECI, boletín de emergencias | 61 días de 2020, 76 de 2021, 104 de 2023 y 22 de 2024, casi todo de enero a mayo |
| `via.interrumpidas.mimp`, `via.restringidas.mimp` | MIMP, «Estado de red vial nacional» | 293 días, 2 de enero de 2025 a 30 de abril de 2026 |
| `via.interrumpidas.mtc`, `via.restringidas.mtc` | MTC | 22 al 26 de octubre de 2026 y todos los días desde el 20 de diciembre. Sigue cada día: la rama `data-vias-mtc` guarda cada reporte, con la vía, el kilómetro, la causa y la fecha de cada corte |
| `via.cortes-nuevos.naturaleza`, `via.cortes-nuevos.protesta` | MTC, registro abierto | Vías nacionales que se cortaron cada día, 1 de enero a 20 de agosto de 2026, también por provincia |

* **No hay nada de 2019 ni de 2022** en estas cuatro. Un día que no está es un día que nadie miró. No se rellena. Para esos años está Provías, abajo.
* **Las cuatro series no se empalman.** La del MIMP incluye vías departamentales; las del MTC son solo nacionales. La del COEN nombra vías una por una y puede traer menos de las que había.
* **Cero:** el reporte fue de todo el país y no nombró ese departamento. Si el boletín fue de un solo departamento, los demás no salen.
* **MIMP:** se usa un cuadro solo si sus sumas dan, por fila y por columna: 298 de 308. Los otros 10 no entran.
* **Una vía cortada no es una ruta cortada.** El número no dice si era la Carretera Central o un camino a un distrito. En La Libertad una misma vía cuenta 98 días.
* **Desde cuándo se supo:** el día siguiente, supuesto. El MTC publica su reporte cada mañana; el MIMP subió los suyos de enero a junio de 2025 con meses de atraso.
* **Licencias:** registro abierto, ODC-BY (https://www.datosabiertos.gob.pe, «Emergencias en la red vial nacional»). Los demás son documentos públicos sin licencia declarada.

## `provias-emergencias.csv.gz` y `via-provias.csv.gz`

* **Qué es:** las emergencias que Provías Nacional atendió en la red vial nacional, una por una: cuándo empezó y terminó, si al empezar el tránsito quedó cerrado o a medias, la vía, el kilómetro, el punto, la causa y si la vía es de concesión. 12 843 filas.
* **Series:** `via.cortes-nuevos-provias.naturaleza` y `.protesta`: cuántos tramos se cerraron del todo ese día, por departamento y en el país. Solo vías que no son de concesión, para que los años se puedan comparar.
* **Fuente:** registro público de emergencias viales de Provías Nacional (MTC). Solo responde desde el Perú: se bajó una vez, el 1 de enero de 2027, mes por mes. No declara licencia. Trae nombres de personas del ministerio; no se copiaron.
* **Años:** enero de 2018 a diciembre de 2026, 108 meses, ninguno vacío.
* **Lo que no trae:** las vías en concesión antes de febrero de 2023, y después a medias: falta el puente de Chancay, de febrero de 2025. Y trae menos que el registro abierto del MTC: de enero a agosto de 2026, 140 cortes por lluvia contra 203, y 22 por protesta contra 60.
* **`fin`** es el día en que todo volvió a la normalidad, no el de la reapertura: no dice cuántos días estuvo cortada.
* **Desde cuándo se supo:** el día siguiente, supuesto.

## ¿Alcanza para medir el efecto de un cierre?

Episodios de 3 días o más con bloqueo, separados por más de 5 semanas, por departamento:

| Alcanza para `efecto` (8 o más) | Alcanza para `asociacion` (4 a 7) | No alcanza |
|---|---|---|
| Lima 12, Puno 12, Piura 11, Arequipa 10, Cusco 10, Loreto 9 | Apurímac 7, Junín 7, La Libertad 7, Áncash 5, Ayacucho 5, Cajamarca 4, Ica 4 | Los otros 12 |

* Varios coinciden: las semanas nacionales de bloqueos son 5. Un efecto medido con ellas se apoya en menos episodios de los que parece.
* **Por lluvia sí alcanza, con Provías.** Cortes totales en vías que no son de concesión, 2019 a 2026, separados por más de 5 semanas: Huánuco 28, La Libertad 26, Áncash 22, Amazonas, Ayacucho y Huancavelica 19, Arequipa, Cusco y Pasco 18, Lima 17, Junín y Puno 16, San Martín 15, Cajamarca 13, Piura y Ucayali 12, Apurímac 8. Los demás, 5 o menos.
* **Pero no en el camino a Lima.** Contando solo los que caen en la ruta usual: Moyobamba 16 y Pucallpa 14; Huánuco 4, Arequipa y Zarumilla 3, Huamanga 2, Chiclayo y Sullana 1, Huancayo y Tarma 0. La Panamericana y la Carretera Central son de concesión, y de ahí vienen casi toda la papa, la cebolla y el limón. Para esos lugares no se puede medir el efecto de un corte por lluvia; el de una protesta, sí en Arequipa 13, Zarumilla 12 y Huánuco 11.
* `via-peajes.csv.gz` mide la caída de camiones todos los meses desde 2014 y cubre los años que aquí faltan.
