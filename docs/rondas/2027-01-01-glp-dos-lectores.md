# 2027-01-01 · La lista de GLP tiene dos lectores

**Pedido.** Que la señal de GLP vehicular no dependa de una sola lectura: que también lea la computadora del Perú, con un orden claro, sin cambiar de lector en
silencio y diciendo qué pasa si no coinciden.

**Qué entra.** El recolector del Perú lee la lista a las 21:00, la cuenta ahí mismo y sube solo cuentas por provincia. GitHub, a las 22:45, arma la señal con
ellas y pide la lista solo si no llegaron. La pantalla dice quién leyó. La regla no cambia. **No es otra fuente:** es otro lector de la misma.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | La señal tenía un solo lector, GitHub, y una negativa la dejaba una semana sin datos. Cada enero, además, la lista empieza de cero | `test_sin_memoria_enero_espera_sus_28_dias_igual_que_hoy` |
| R1 | Meta: una lectura por noche, de cualquiera de los dos, con las mismas cuentas. Roles: DOM, DSV, QRE, SEC, ARC | `test_el_peru_y_github_dicen_lo_mismo_de_la_misma_lista` |
| R2 | Se leyeron el recolector, su copia arrastrada (`carry_forward`), su presupuesto de 25 minutos y su actualización | `test_una_copia_de_anoche_no_pasa_por_la_de_hoy` |
| R3 | Rutas, abajo | `test_con_la_memoria_enero_se_puede_contar_desde_los_primeros_dias` |
| R4 | Objeciones, abajo | `test_si_la_corrida_se_repite_la_misma_noche_no_se_pide_otra_vez` |
| R5 | `glp_equipo.py` (el Perú), `glp_orden.py` (GitHub), el recolector, el flujo, el contrato y la pantalla | `test_de_la_maquina_al_sitio` |
| R6 | Deriva simulada: negativa, dirección mudada, red cortada, formato distinto, lista vieja, cuentas dañadas y memoria rota | `test_unas_cuentas_que_no_cuadran_no_se_usan_y_lee_github` |
| R7 | Cambio de año con dos días perdidos, domingo, equipo apagado, poco tiempo y corrida repetida | `test_con_mas_de_dos_dias_perdidos_no_se_juzga_y_dice_desde_cuando` |
| R8 | Este registro. Falta una noche de verdad en la computadora del Perú. Sin revisar por DOM, DSV, QRE, SEC ni ARC | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Los dos leen cada noche y se comparan | Dos descargas de una lista de 1,2 GB por día a un servidor del Estado, para un dato que casi siempre será igual |
| El equipo sube la lista y GitHub la cuenta | La lista trae RUC, dueño y dirección de cada grifo |
| El equipo decide si hay señal | La regla quedaría en una computadora que nadie ve. Sube cuentas; decide GitHub |
| **El Perú lee y cuenta, GitHub decide y releva** | Elegida |

1. Una copia de anoche se toma por la de hoy y la señal se queda quieta sin que nadie lo note. Fixed: cuenta la hora del intento. `test_una_copia_de_anoche_no_pasa_por_la_de_hoy`.
2. El recolector repite la corrida cada media hora si no pudo subir, y pediría la lista cinco veces. Fixed: anota el pedido antes de hacerlo.
   `test_si_la_corrida_muere_a_mitad_del_pedido_queda_anotado_que_se_pidio`.
3. OSINERGMIN se niega al Perú y GitHub insiste la misma noche: sería esquivar la negativa. Fixed: nadie más pide esa noche.
   `test_si_el_peru_falla_lee_github_salvo_que_osinergmin_haya_dicho_que_no`.
4. La memoria del equipo es una lista de grifos. Fixed: el código va cambiado por uno al azar, solo lo lee su dueño y no sube. `test_la_memoria_no_guarda_de_quien_es_nada_y_solo_la_lee_su_dueno`.
5. Una provincia con ocho grifos señala a un negocio. Fixed: con menos de 12 solo va en el total. La misma prueba.
6. Con la memoria, enero de 2027 se vería antes de juzgar la regla. Fixed: empieza vacía y sale el mismo 29 de enero. `test_sin_memoria_enero_espera_sus_28_dias_igual_que_hoy`.
7. GitHub deja de poder leer y nadie lo sabe hasta que hace falta. Fixed: lee los domingos. `test_fuera_de_su_turno_no_pide`.
8. Le quita tiempo a las demás fuentes del recolector. Fixed: va al final y con un plazo. `test_sin_tiempo_no_empieza`.
9. Si OSINERGMIN deja de publicar la lista, ninguno de los dos sirve. Trade-off T2000.
10. Las cuentas que se guardan para enero de 2028 ([ronda](2027-01-01-glp-cuentas-de-un-ano-a-otro.md)) salían solo de las lecturas de GitHub: con el equipo leyendo,
    a ese archivo le faltaría justo diciembre. Fixed: el equipo también las cuenta y las sube. `test_las_noches_del_peru_anotan_lo_mismo_que_anotaria_github`.
11. La lista se lleva los 25 minutos de la corrida y nadie mide las fuentes esa noche. Fixed: se guardan los 180 segundos que pide la medición.
    `test_deja_tiempo_para_medir_las_fuentes`.
12. Un intento con poco tiempo no alcanza, el equipo descansa siete días y su memoria, que perdona dos, deja enero sin señal. Fixed: solo
    descansa si tuvo los 600 segundos. `test_un_intento_corto_o_que_no_bajo_nada_no_descansa`.
13. En diciembre la casa bajaría hasta 1,2 GB cada noche. Fixed: pide solo los días que le faltan y nunca pasa de 300 MB.
    `test_con_memoria_pide_solo_los_ultimos_dias_y_cuenta_lo_mismo`, `test_lo_que_pesa_mas_de_lo_que_se_puede_bajar_se_corta_antes`.
14. OSINERGMIN pide en su robots.txt una pausa de más de 10 segundos y la lista no la hace, porque su pausa era fija (lo encontró la revisión
    automática del pull request). Fixed: los dos lectores esperan 30 segundos entre pedidos, la pausa más larga que el proyecto le respeta
    a una entidad pública, y el equipo cuenta también la que corre desde lo último que le pidió a ese servidor. Cuesta hasta un minuto más por noche.
    `test_la_pausa_que_pide_osinergmin_cuenta_desde_el_pedido_anterior_de_la_noche`.

| N.º | Fecha | Qué se acepta | Qué cuesta | Por qué | Cuándo se revisa |
|---|---|---|---|---|---|
| T2000 | 2027-01-01 | Dos lectores de una sola fuente | Si OSINERGMIN cambia o retira la lista, no hay señal | No se halló otra lista abierta con los días que registró cada grifo | Cuando haya otra fuente probada |
| T2001 | 2027-01-01 | Si al equipo del Perú no le alcanza el tiempo, esa noche lee GitHub | Esa única noche la lista se baja en parte dos veces | La otra salida es una noche sin datos. Si el equipo la esperó 600 segundos enteros, después descansa siete días | Si pasa más de una vez al mes |
| T2002 | 2027-01-01 | Después de una negativa al Perú, nadie pide esa noche | Una noche sin lectura nueva | Pedir desde otro lado en el acto sería no aceptar la negativa | Si hay más de una negativa en un mes |
| T2003 | 2027-01-01 | El límite de 5 % entre dos lecturas es un criterio, no una medida | Puede esconder una lectura buena o dejar pasar una mala | Todavía no hay dos lecturas del mismo día para medirlo | Con un mes de los dos lectores |
| T2004 | 2027-01-01 | La corrida de GitHub pasa de las 21:25 a las 22:45 | En el peor caso termina dos minutos antes de la del sitio | Tiene que empezar cuando el equipo del Perú ya no puede empezar | Si una corrida pasa de 40 minutos |
| T2005 | 2027-01-01 | El equipo guarda 45 días de qué grifo registró, bajo un código al azar | Un archivo privado más en esa computadora | Es lo único que deja cruzar el año sin esperar 28 días | En febrero de 2028 |
| T2006 | 2027-01-01 | El equipo lee al final de su corrida, y solo si quedan cinco minutos | En una noche lenta lee GitHub | Las otras fuentes no tienen relevo | Con un mes de tiempos en su registro |
| T2007 | 2027-01-01 | Si esa noche fallan todas las fuentes del equipo, tampoco queda anotada la falla de esta | La pantalla dice que no llegó la lectura, sin el motivo exacto | El recolector conserva entonces la copia anterior entera | Si se cambia ese comportamiento |
| T2008 | 2027-01-01 | En las cuentas para 2028, el equipo no nombra una provincia que en dos semanas no llega a 12 grifos | De esa provincia faltan días, aunque GitHub sí los habría anotado | Su cuenta señalaría a pocos negocios. Falta el dato, no se escribe un cero | Si le pasa a una provincia que ya se revisaba |
| T2009 | 2027-01-01 | El equipo del Perú no baja más de 300 MB por noche | Si OSINERGMIN solo manda la lista entera, desde marzo queda un lector, GitHub, y el equipo no puede cruzar enero de 2028 | Es la conexión de una casa. El límite se cambia en `config/senal-glp.json` | Después de la primera noche, cuando se sepa si acepta partes |
| T2016 | 2027-01-01 | Con memoria, el equipo pide los días que le faltan y cinco más, no 43 | Una corrección de OSINERGMIN a un día más viejo no entra en su memoria | Baja 54 MB en vez de 200 | Si las dos lecturas difieren en días viejos |
