# 2027-01-01 · El equipo del Perú cuenta el GLP a las 0:20

**Pedido.** Que las cuentas de GLP de cada noche se guarden solas, sin que nadie ejecute nada, con una sola actualización del equipo del Perú.

**Qué entra.** Un disparo más en la tarea que el equipo ya tiene, a las 0:20 de Lima. Baja el Excel de últimos precios, le pasa la cuenta que ya existía
(`tools/combustibles_noche.py`, sin cambiarla) y lo borra. Se apaga en `config/glp-noche.json`, con `"equipo": false`, sin tocar el equipo. **No sale en el sitio.**

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Las cuentas salían solo si alguien ejecutaba el script: un día sin nadie es un día perdido | `test_solo_la_tarea_programada_cuenta_y_lo_hace_antes_de_recolectar` |
| R1 | Meta: una copia por noche, dos pedidos como mucho, y que una falla suya no toque las demás fuentes. Roles: DOM, QRE, SEC, ARC | `test_una_noche_se_pide_una_sola_vez` |
| R2 | Se leyeron el recolector, su horario en los tres sistemas, su instalador, su candado y su kit | `test_el_disparo_de_las_0_20_esta_en_la_misma_tarea` |
| R3 | Rutas, abajo | `test_toca_desde_las_0_05_hasta_el_mediodia` |
| R4 | Objeciones, abajo | `test_si_la_corrida_muere_esa_noche_no_se_pide_otra_vez` |
| R5 | `collector_noche.py`, el disparo, el kit y el interruptor | `test_cuenta_sube_solo_numeros_y_no_toca_lo_demas_de_la_rama` |
| R6 | Deriva simulada: negativa, verificación antirobots, error del servidor, enlace mudado a otro sitio, Excel que no es Excel | `test_solo_se_baja_el_excel_que_sigue_en_osinergmin` |
| R7 | Año nuevo, 29 de febrero, equipo dormido o que se apaga a mitad, sin red al despertar, otra corrida en curso | `test_la_noche_es_la_que_acaba_de_terminar` |
| R8 | Este registro. Falta una noche de verdad en la computadora del Perú. Sin revisar por DOM, QRE, SEC ni ARC | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Otra tarea programada, aparte | Otro instalador, otro desinstalador y otro aviso que se puede romper sin que nadie lo note |
| Contar a las 21:00, con lo demás | Faltan las tres últimas horas del día, y quien registra en ellas parecería callado |
| Que lo haga GitHub | OSINERGMIN ya le negó el archivo una vez; el equipo del Perú sí lo abre |
| **Un disparo más en la misma tarea** | Elegida |

1. El equipo insiste cada vez que se reinicia. Fixed: anota la noche antes de pedir. `test_si_la_corrida_muere_esa_noche_no_se_pide_otra_vez`.
2. OSINERGMIN dice que no y el equipo vuelve al día siguiente. Fixed: descansa siete días. `test_una_negativa_descansa_siete_dias`.
3. La página enlaza un archivo de otro sitio. Fixed: solo `https` en `osinergmin.gob.pe`. `test_solo_se_baja_el_excel_que_sigue_en_osinergmin`.
4. El Excel, con el dueño de cada grifo, o la clave de GitHub quedan en el disco. Fixed: carpeta temporal que se borra también si falla.
   `test_el_excel_y_la_clave_se_borran_al_terminar_y_tambien_si_la_cuenta_falla`.
5. Alguien ve las cuentas de enero antes de juzgar la regla. Fixed: nada sube hasta el 15 de febrero, y el latido dice solo la noche y cómo fue.
   `test_el_latido_lleva_la_noche_y_el_motivo_pero_ninguna_cuenta`.
6. Una falla de esta cuenta deja sin copia a las demás fuentes. Fixed: nunca lanza. `test_lo_inesperado_no_lanza_ni_repite_un_texto_con_la_clave`.
7. Al despertar todavía no hay red y se pierde la noche. Fixed: espera un minuto, y si no llegó a OSINERGMIN puede intentarlo otra vez.
   `test_sin_github_no_pide_nada_y_esa_noche_puede_intentarlo_otra_vez`.
8. Una descarga que no termina deja la tarea corriendo para siempre, y el equipo no vuelve a recolectar. Fixed: se corta a los 30 minutos.
   `test_una_cuenta_colgada_se_corta`.
9. El kit sale sin un archivo que la cuenta necesita. Fixed: la prueba la corre desde el kit descomprimido. `test_el_kit_trae_lo_que_la_cuenta_necesita`.

| N.º | Fecha | Qué se acepta | Qué cuesta | Por qué | Cuándo se revisa |
|---|---|---|---|---|---|
| T2010 | 2027-01-01 | Dos pedidos más por noche a OSINERGMIN: su página y un archivo de 2 MB | Carga a un servidor del Estado, aunque poca y de madrugada | El archivo se rehace cada hora: lo que no se cuenta esa noche se pierde | Cuando alguien publique el historial |
| T2011 | 2027-01-01 | Un solo intento por noche, sin repetir si el servidor falla | Una noche perdida se estima con la siguiente, con un rango | Insistir de madrugada a un servidor que falla no es cortés | Si se pierden más de dos noches en un mes |
| T2012 | 2027-01-01 | Si el equipo dormía, cuenta hasta el mediodía | Cuanto más tarde, más grifos ya borraron su fecha de ayer: el número pasa a ser un rango | Un rango sirve más que nada, y la copia dice su hora | Con un mes de horas reales |
| T2013 | 2027-01-01 | Windows no tiene el disparo de las 0:20 | Un equipo con Windows no cuenta solo | Su tarea usa una sola hora con repeticiones, y el equipo de hoy es una Mac | Si el recolector pasa a Windows |
| T2014 | 2027-01-01 | Si falta la copia de las 21:00, las 0:20 son un reintento más | Un pedido más a cada fuente en las noches malas | Es la misma tarea, y recuperar esa copia ayuda a todos | Si alguna fuente se queja |
| T2015 | 2027-01-01 | Una negativa a este archivo no detiene la lectura de la lista diaria, ni al revés | Se puede pedir un archivo la noche en que negaron el otro | Son dos archivos con usos distintos, y cada uno tiene su descanso | Con la primera negativa |
