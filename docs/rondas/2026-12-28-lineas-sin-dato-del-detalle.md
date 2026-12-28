# 2026-12-28 · «Detalle»: cada línea atrasada o sin dato, de dónde viene y qué se pudo llenar

Pedido del dueño: revisar «Detalle» y sus temas, hallar cada línea que diga atrasado, sin dato o algo parecido, buscar la causa de
raíz y una fuente, primero en las que ya se leen y después en nuevas.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se corrió el lector con las fuentes de verdad y se listó cada indicador que no estaba al día, con su motivo. Las causas son cuatro: la institución no publicó, no hay medición en ese lugar, el dato está y no lo leíamos bien, o espera un paso nuestro | Sin prueba: es un inventario |
| R1 | Meta: lo que está publicado se muestra; lo que no, dice quién no lo publicó y desde cuándo. Ningún plazo se amplía | `test_un_dato_de_mas_de_siete_dias_se_ve_atrasado` |
| R2 | Con respuestas reales: ocho represas de la AUTODEMA, 31 días de la SUNASS y la capa de ríos | `test_coincide_con_el_senamhi_en_los_embalses_de_la_misma_fecha` |
| R3 | Las rutas que se buscaron, abajo | |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_autodema.py` es nuevo. Cambian `ext_senamhi.py`, `ext_sunass.py`, `ext_midagri.py` y `modelo3.js` | |
| R6 | Veintitrés mutaciones; todas hacen fallar una prueba | `test_tablero_externo_autodema.py`, `_senamhi`, `_servicios`, `_boletines`, `tablero-pantallas.test.mjs` |
| R7 | La AUTODEMA caída, vacía, en otra unidad o con una represa nueva; el SENAMHI caído; un corte sin distrito | `test_si_la_autodema_falla_queda_el_senamhi_sin_huecos_repetidos`, `test_si_el_senamhi_falla_quedan_las_represas_de_la_autodema` |
| R8 | Otra corrida con las fuentes de verdad: 29 de 33 respondieron y el documento cumple el contrato | Sin prueba: depende de la red |

## Lo que se buscó

| N.º | Dónde | Qué dio | Decisión |
|---|---|---|---|
| 1 | SENAMHI, capa de embalses | Cinco de 24 con más de 7 días | La causa está en la capa, no en nuestra lectura |
| 2 | AUTODEMA, SIMHEI | Ocho represas, dato del día | **Sí** |
| 3 | COES, informe diario de operación | Viconga, Junín, Aricota y otros que ya están al día; ninguno de los atrasados | No |
| 4 | EGASA, PEBLT, SEDAPAL | Sin tabla pública | No |
| 5 | Proyecto Especial Tacna | Verificación antirobots | No se rodea |
| 6 | ANA, SNIRH | No abre fuera del Perú | Idea para el recolector del Perú |
| 7 | SENAMHI, informe estacional | Embalses hasta el 26 de noviembre: más viejo que la capa | No |
| 8 | SENAMHI, capas de lluvia diaria | Ninguna estación en el Callao | No |
| 9 | Aeropuerto del Callao (METAR) | Dice si llueve, sin cantidad ni umbral | No |
| 10 | SENAMHI, ríos por cuenca | Cinco estaciones en el Rímac y el Chillón | **Sí**, para el Callao |
| 11 | SENAMHI, nombres de distritos en quebradas | Cinco escritos de otra forma o cortados | **Sí** |
| 12 | Tabla de cortes con distrito | 37 de sus cortes son del Callao | **Sí** |
| 13 | SUNASS, zonal de cada corte | Dice qué cortes no pueden ser del Callao | **Sí** |
| 14 | MIDAGRI, boletín | «Similar al promedio» es un resultado, no un dato que falte | **Sí** |
| 15 | MTC, causa de cada tramo | Derrumbes y deslizamientos que cortan vías | **Sí** |
| 16 | CDC, boletines | Diarreas y respiratorias siguen en la SE 48 | La causa es del CDC |
| 17 | INDECI, noticias y publicaciones en gob.pe | Hechos sueltos; ningún acumulado nacional | No |
| 18 | OPS y prensa, daños en el país | El último acumulado nacional hallado es del 20 de marzo | No |
| 19 | SUSALUD, camas | Ninguna tabla actual que responda | No |

## Decision red team

**La AUTODEMA reemplaza la fila del SENAMHI cuando es igual de nueva o más.** Alternativas: mostrar las dos filas (la misma represa con
dos porcentajes) o usarla solo si el SENAMHI pasa de 7 días (la fila cambiaría de fuente cada semana).

1. Su unidad está mal escrita y puede corregirse: todo saldría vacío. Fixed: `test_un_volumen_en_otra_unidad_o_imposible_no_se_publica`.
2. Si cae, la misma represa saldría dos veces, una sin dato. Fixed: `test_si_la_autodema_falla_queda_el_senamhi_sin_huecos_repetidos`. La revisión automática halló el caso por turnos (cae una y después la otra), que repetía ocho `id` y hacía rechazar el documento. Fixed: `test_las_dos_fuentes_caen_por_turnos_y_ninguna_represa_se_repite_ni_se_pierde`.
3. Su porcentaje no es el del SENAMHI. Trade-off T250.
4. El SENAMHI puede tener el dato más nuevo. Fixed: `test_si_el_senamhi_es_mas_nuevo_queda_el_suyo`.
5. Una represa nueva saldría con el nombre de otra. Fixed: `test_una_represa_nueva_se_avisa_y_no_se_le_pone_nombre`.

**El Callao toma el nivel del Rímac y del Chillón.** Alternativas: dejarlo sin dato o usar el modelo SONICS (no es una medición).

1. Una estación alta puede estar en rojo sin que el agua llegue. Trade-off T251.
2. Se leería como estaciones del Callao. Fixed: el nombre dice de qué ríos son, `test_el_callao_muestra_los_rios_que_llegan_a_el`.
3. La misma regla daría a Pasco un nivel de aguas abajo. Fixed: la misma prueba exige que Pasco siga sin dato.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T250 | 2026-12-28 | Ocho embalses llevan el porcentaje de la AUTODEMA y no el del SENAMHI | Hasta 2,4 puntos de diferencia, y el primer día «desde ayer» compara una fuente con otra | Es el operador, publica cada día y el otro llevaba hasta 46 días de atraso | Si difieren más de 5 puntos en la misma fecha |
| T251 | 2026-12-28 | El Callao lleva el nivel más alto de las estaciones del Rímac y del Chillón | Puede ponerse en rojo por una crecida que baje antes de llegar | Los dos ríos desembocan ahí, y avisar de más es mejor que «sin dato» | Si el SENAMHI pone una estación en el Callao |
