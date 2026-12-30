# 2026-12-30 · «35 días, en Cerro Azul»: cuánto va, cuánto falta y de dónde sale

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La persona a cargo leyó «35 días, en Cerro Azul» en la ventana de cortes de agua y no se entendía (R35, PR 234). Es la segunda vez: la anterior se arregló con «contando otro corte seguido», que tampoco decía que 6 de los 35 días todavía no pasaban | `un corte de un solo registro también separa lo que va de lo que falta, y no habla de otros` |
| R1 | Meta: que el recuadro diga de cuándo a cuándo, cuánto va, cuánto falta y qué se juntó, para cualquier zona y fecha. No cambian el color ni la regla que une cortes. Es la corrección de una vista ya publicada: no abre una puerta nueva | `«35 días» dice de cuándo a cuándo, cuánto va, cuánto falta y que junta dos registros` |
| R2 | `cortes_sunass.csv`, rama `data-cortes-agua`, lectura `a25d7d68`: el 078580 va del 1 dic 9:00 al 15 dic 18:00 y el 079178, del 15 dic 14:15 al 5 ene 18:00, los dos en AA. HH. Puente Tabla, con 215 conexiones. Son 849 horas; el 30 a las 14:00 iban 29 días. Las causas son distintas y el registro no dice si el agua volvió | `test_un_corte_dice_su_distrito_sus_conexiones_y_sus_horas` |
| R3 | Tres rutas. Contar las horas hacia atrás desde el retorno, en la página: con la tabla del 15 de setiembre al 30 de diciembre, vista cada 6 horas, en 253 de las 454 veces que un corte abierto se junta con otro, el tramo termina después que él, y la fecha saldría mal. Poner 29 como cifra grande: el orden y el color miran el total, y podría no ser el corte que lleva más tiempo. Elegida: el robot, que ya conoce el tramo, lo escribe | `si a este corte lo sigue otro, las fechas son las de los dos y no las de su retorno menos las horas` |
| R4 | Cinco formas de fallar, abajo | Abajo |
| R5 | `Seguidas` en `ext_sunass_detalle.py`, `duracion` y `avance` en `cortes.js`, `elMasLargo` en `cortes-vista.js` | `test_el_tramo_llega_hasta_donde_vuelve_el_ultimo_aunque_este_corte_vuelva_antes` |
| R6 | A 1366 × 768 y a 390 × 844 se lee entero, en las dos pestañas. Once cambios puestos a propósito, uno por uno, y primero la copia sin cambios, que pasó; las pruebas notaron los once | `test_el_corte_mas_largo_se_explica_entero_en_la_portatil_y_en_el_telefono` |
| R7 | Si el robot cambia la frase, o el documento es anterior a este cambio, la página dice lo de antes y no inventa fechas | `un documento que todavía no trae el tramo no inventa fechas`, `las horas seguidas que escribe el robot son las que se leen aquí` |
| R8 | No se sabe si en Cerro Azul volvió el agua entre un registro y otro: la ventana lo dice. Falta la revisión de otra sesión y ver el sitio publicado | Sin prueba: es un informe |

## Decision red team

Decisión: el robot escribe el tramo dentro de `nivel.texto`, y la página separa lo que va de lo anunciado.

1. A un corte lo sigue otro anunciado y la fecha de inicio sale mal. Fixed: `test_el_tramo_llega_hasta_donde_vuelve_el_ultimo_aunque_este_corte_vuelva_antes`.
2. Van y faltan no suman el total por el redondeo. Fixed: con las dos partes en días, lo que falta es el total menos lo que va; `«35 días» dice de cuándo a cuándo, cuánto va, cuánto falta y que junta dos registros`. Trade-off T801 si una no llega a un día.
3. Un corte de varios días que recién empieza diría «van 0 días». Fixed: `un corte de varios días que recién empieza o ya termina da en horas la parte que no llega a un día`.
4. Se junta más de dos registros, como los tres de Canoas de Punta Sal (468 horas). Fixed: el número sale del robot y no va escrito en la página.
5. «Junta 2 registros» hace pensar que fue un solo corte comprobado. Fixed: la nota dice que no se sabe si el agua volvió entre uno y otro; `«35 días» dice de cuándo a cuándo, cuánto va, cuánto falta y que junta dos registros`.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T801 | 2026-12-30 | Los días se redondean, y la parte que no llega a un día va en horas | «3 días: van 5 h y faltan 2 días» puede no sumar exacto | Las fechas van al lado, y la hora del retorno está en la línea del distrito | Si alguien pregunta por la suma |
| T802 | 2026-12-30 | La cifra grande sigue siendo el total, con lo anunciado, y no los días que ya pasaron | Quien lee solo la cifra puede creer que ya pasaron 35 días | Es la que ordena y da el color; al lado se lee cuánto va y cuánto falta | Si se vuelve a leer mal |
