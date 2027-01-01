# 2027-01-01 · Una cuenta de GLP por provincia y día, para que enero de 2028 no quede sin señal

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Lo que ya falló aquí y vuelve a tocar: un «sin dato» tomado por cero, un archivo roto que se pisó y un primer día cortado que se contó entero | `test_glp_diario.py`: cada una se simula |
| R1 | La señal queda sin datos del 1 al 28 de enero. Se buscó si las cuentas por provincia bastan para pasar de un año al otro. Papeles: DSV, PRL, QRE | `test_diciembre_y_enero_quedan_seguidos_aunque_la_lista_empiece_de_nuevo` |
| R2 | No bastan para la regla actual: pide los días de cada grifo. Dos países inventados con las mismas cuentas de diciembre y la misma lista de enero dan respuestas contrarias. Leer las dos listas juntas sí da lo mismo que una lista seguida | `test_con_las_dos_listas_enero_se_juzga_desde_el_primer_dia` |
| R3 | Tres caminos: leer las dos listas, si OSINERGMIN deja la vieja; una regla nueva que solo use cuentas; guardar los días de cada grifo. El tercero se descarta: aquí solo se guardan cuentas | [Para enero de 2028](../tablero/glp-senal.md#para-enero-de-2028) |
| R4 | Las objeciones, abajo | Las pruebas que se nombran |
| R5 | Un módulo, `glp_diario.py`, que anota en `cuentas.json` cuántos grifos registraron ese día o el anterior. La regla, el documento de la señal y el sitio no cambian | `test_la_senal_es_la_misma_con_cuentas_o_sin_ellas` |
| R5, otra vez | Las cuentas dependían de la señal: apagarla en febrero las cortaba. Ahora cada una tiene su interruptor | `test_cada_interruptor_apaga_lo_suyo`, `test_apagada_la_senal_las_cuentas_siguen_y_no_llegan_al_sitio` |
| R6 | Se rompió el programa y el flujo de 27 maneras, una por vez: las pruebas vieron 26. La que no vieron era un límite que otro ya ponía, y se quitó. Con los interruptores se rompió de 6 maneras más, y las pruebas vieron las 6 | `test_glp_diario.py`, `test_glp_flujo.py` |
| R7 | Se simuló: un día que falta, el final del archivo solo, registros que llegan tarde, una provincia que desaparece, el cambio de año, un archivo de cuentas roto y una lectura que no llega, cambia de formato o es más vieja | `test_glp_diario.py` |
| R8 | La regla que solo usa cuentas no está en el programa y no está probada. Falta compararla durante 2027. Volver atrás: `"cuentas": false` en `config/senal-glp.json` | Sin prueba: es el informe |

## Decision red team

1. Las cuentas de enero se ven antes de juzgar enero. Fixed: no se guarda ningún día anterior al 1 de febrero de 2027 (`test_enero_de_2027_no_se_guarda_antes_de_juzgarlo`).
2. Una cuenta de un solo grifo señala a un negocio. Fixed: una provincia que nunca llegó a 12 solo va en el total (`test_una_provincia_que_cae_a_cero_se_guarda_con_cero_y_una_chica_nunca_sale`).
3. Un día sin filas se guarda como cero. Fixed: no se guarda, ni el que le sigue (`test_un_dia_que_falta_no_se_guarda_ni_el_siguiente`).
4. Una falla de este archivo apaga la señal. Fixed: la señal sale igual y la corrida queda en rojo (`test_un_archivo_roto_no_se_pisa_la_corrida_sale_en_rojo_y_la_senal_sigue`).
5. Alguien cree que enero de 2028 ya está resuelto. Fixed: el documento dice que la regla nueva no está probada y que el programa no la aplica.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T930 | 2027-01-01 | Enero de 2027 queda sin señal hasta el 29 | Un desabastecimiento de ese mes no se ve en el Tablero | Con cuentas solas habría que cambiar la regla, y mostrarlo antes quitaría valor a la prueba de enero | En enero de 2028 |
| T931 | 2027-01-01 | Las cuentas tienen su propio interruptor y siguen aunque se apague la señal | Con la señal apagada se le sigue pidiendo la lista a OSINERGMIN una vez al día, sin que nada se vea en el Tablero | Sin un año de cuentas no hay con qué probar la regla nueva. Con los dos interruptores apagados no se pide nada | En febrero de 2027, al juzgar enero |
| T932 | 2027-01-01 | Un grifo cerrado cuenta como uno que calló, y uno nuevo puede tapar a otro | La regla que salga de estas cuentas será menos precisa | Saberlo pide guardar qué grifo es | Al comparar las dos reglas, a fines de 2027 |
| T933 | 2027-01-01 | Faltan siempre el último día del año y el primero | La comparación usa 26 días de los 28 | El 31 de diciembre llega a medias y el 1 de enero necesita al anterior; se ven como días sin dato | En enero de 2028 |

Not reviewed by DSV, PRL, QRE.
