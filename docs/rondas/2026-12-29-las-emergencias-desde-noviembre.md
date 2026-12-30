# 2026-12-29 · Las emergencias desde noviembre

El Tablero contaba los daños por lluvias y huaicos «desde el 24/12», porque de ahí es el primer reporte del COEN que se guardó. Los reportes
de emergencias del [Congreso](https://www3.congreso.gob.pe/riesgodesastres/reportes/2026/), con datos del INDECI, permiten empezar el 1 de noviembre.

| Cifra del país | Antes | Ahora |
|---|---|---|
| Fallecidos por lluvias e inundaciones | 3 | 5 |
| Desaparecidos por lluvias e inundaciones | 0 | 1 |
| Heridos por lluvias e inundaciones | 2 | 2 (entra uno y sale el de una tormenta eléctrica) |
| Damnificados por lluvias e inundaciones | 672 | 1813 |
| Afectados por lluvias e inundaciones | 7361 | 17 049 |
| Viviendas destruidas por lluvias e inundaciones | 10 | 29 |
| Fallecidos por huaicos y deslizamientos | 90 | 90 |
| Damnificados por huaicos y deslizamientos | 494 | 506 |
| Afectados por huaicos y deslizamientos | 896 | 1036 |

Los dos fallecidos que faltaban son de Huarmaca (4/12) y Vichayal (11/12), en Piura.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Pedido del otro equipo: recuperar lo que se pueda desde el 1 de noviembre, cada emergencia una vez | Los 36 reportes, del 2/11 al 24/12 |
| R1 | Meta: que el total sea el de la temporada. Roles: DOM (qué cuenta), QRE (las pruebas), privacidad (solo cifras) | Las de R5 |
| R2 | Se leyeron 950 filas por la posición de cada palabra. La suma de cada reporte se comparó con el resumen de su portada: coinciden los fallecidos de todos | `test_los_fallecidos_de_cada_reporte_suman_los_de_su_portada` |
| R3 | Rutas: leer los PDF en cada corrida, anotar un total a mano, o guardar las emergencias en un archivo. **Elegida:** el archivo, porque esos reportes ya no cambian | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_coen_noviembre.py` y `emergencias-noviembre.json`: 110 emergencias, casi todas con alguna cifra. Las que el COEN ya cuenta no se suman | `test_suma_los_dos_fallecidos_por_lluvias_que_faltaban_y_no_repite_los_que_ya_estaban`, `test_cuando_el_coen_ya_la_cuenta` |
| R5 | Solo la tormenta eléctrica queda fuera, en lo recuperado y en lo nuevo. Cada emergencia guarda el día en que ocurrió | `test_solo_la_tormenta_electrica_queda_fuera`, `test_cada_emergencia_guarda_el_dia_en_que_ocurrio_y_no_el_de_su_reporte_ni_el_de_la_carga` |
| R6 | Lo agregado no se compara con ayer: dos fallecidos de principios de diciembre no murieron hoy | `test_lo_que_se_agrega_de_antes_no_parece_ocurrido_desde_ayer` |
| R7 | Una emergencia ya no deja de contar a los 30 días. De las viejas queda en memoria un solo reporte | `test_una_emergencia_cuenta_toda_la_temporada_y_de_la_vieja_queda_un_reporte` |
| R7 | Codex pidió archivar los reportes. Con las frases de los 36 leídas otra vez faltaban dos: La Cruz (14/11, 202 afectados), de una ficha muy larga que se leyó cortada, y Huaraz (30/11, 2 afectados), que el reporte escribe «Lluvia intensas» | `test_el_archivo_trae_las_emergencias_y_las_cifras_de_los_reportes_ni_una_mas`, `test_los_fallecidos_de_cada_reporte_suman_los_de_su_portada` |
| R7 | Lo halló pillb1: en Tambo Grande hubo dos emergencias el 22/11, y la del segundo reporte había reemplazado a la del primero, con 15 damnificados | `test_dos_emergencias_del_mismo_dia_y_distrito_suman_las_dos` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

1. ¿Y si una se cuenta dos veces? Fixed: basta que coincidan el lugar y la fecha, con tres días de margen, aunque el peligro tenga otro nombre. Ante la
   duda no se suma.
2. ¿Y si los dos difieren? Fixed: vale el COEN. Ascensión tiene 23 fallecidos en el Congreso y 25 en el COEN: queda 25.
3. ¿Las tormentas eléctricas son lluvias? Hasta que los expertos respondan, no: tampoco las de los reportes nuevos, para que el mismo hecho se cuente
   igual venga de donde venga. Son 2 fallecidos (Checca, 15/11; Huamachuco, 22/11) y 3 heridos, y la fuente lo dice. Hoy sale del total un herido, el
   de San Antonio (Apurímac), del 24/12. Una «lluvia con tormenta» sigue contando.
4. El derrumbe de Quiruvilca (17/12) dice «personas fallecidas» sin número. Fixed: no se supone ninguno, y se dice.
5. No hubo reporte el 3, el 8 ni el 9 de diciembre. El siguiente trae lo de esos días, pero algo pudo faltar: el total sigue siendo «al menos».
6. ¿Y si se pierde la memoria del robot en febrero? Los reportes que ya salieron de la rama no vuelven y el total baja. Fixed: la fuente dice qué días
   faltan y la corrida lo avisa (`test_el_hueco_sale_con_las_cifras_y_en_el_registro`).
7. La portada del 24/12 dice 7495 afectados y sus fichas, 2924. No se contradicen: los otros 4571 son «personas usuarias afectadas» de Piura, sin luz,
   agua o desagüe. No son afectados por daños, y no se suman. En fallecidos coinciden todos los reportes.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T534 | Si el COEN nombra todo un departamento, lo del Congreso en él y en esos días no se suma | El total puede quedar corto: es un mínimo |
| T533 | Se cuenta toda la temporada, no los últimos 30 días | Hay que mover `TEMPORADA` antes de la siguiente |
