# 2026-12-29 · Números ocultos que se sabían restando

Hallazgos S3 y E4 de la auditoría de indicadores en el PR 234 (pillb2), confirmados por el otro equipo. De 1 a 4 personas no se da el número
de un departamento, pero si solo uno está oculto, es el total del país menos los demás. El 29 de diciembre pasaba en dos cifras: los casos de
dengue del año y las camas ocupadas por dengue.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla anterior que toca: ninguna registrada; la regla de menos de 5 se aplicaba a cada fila sin mirar a las demás | `test_se_oculta_lo_justo` |
| R1 | Meta: que restando queden siempre dos valores posibles o más. Roles: DOM, QRE y UXA | `test_restando_siempre_quedan_dos_valores_o_mas` |
| R2 | Medido con la corrida de hoy: 2 cifras del día y 31 semanas de la historia. También con dos ocultos se puede saber, si suman 2 u 8 | `test_se_oculta_lo_justo` |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_ocultos.py`, nuevo. Lo usan el documento (`externo.py`) y la historia por semana (`ext_serie.py`) | `test_las_filas_ocultan_al_siguiente_y_no_dicen_que_sea_de_menos_de_5` y `test_la_historia_por_semana_oculta_igual_que_la_fila` |
| R6 | La prueba busca todos los valores que cuadran, sin usar la cuenta del código. Con las 199 semanas de 2026 que ocultan alguno, ninguna se puede saber | `test_restando_siempre_quedan_dos_valores_o_mas` |
| R7 | Las cifras que no suman el país (la peor semana de cada departamento) no ocultan nada más | `test_si_los_departamentos_no_suman_el_pais_no_se_oculta_nada_mas` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| No dar el total del país | Es la cifra que más se mira |
| Dar el país redondeado | Cambia todas las cifras por una, y no cuadraría con la fuente |
| Ocultar siempre dos | Con 1 y 5 todavía se sabe; y con varios ocultos sobra |
| **Ocultar el siguiente más bajo, hasta que no se pueda saber** | Elegida. Esconde lo menos posible |

1. Los hospitales de ese departamento pueden dejar ver cuánto tiene. Fixed: cuentan como su mínimo, y si con eso se sabe se oculta otro (`test_la_lista_de_hospitales_no_deja_saberlo_por_otro_lado`).
2. El que se oculta tiene 5 o más: decir «menos de 5» sería falso. Fixed: dice por qué no se da.
3. El panel del MINSA y la sala del CDC son públicos y dan todos los números. Trade-off T514: es la regla que ya sigue el Tablero, y así la cumple de verdad.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T514 | Se oculta un departamento más | Hoy, Arequipa en los casos de dengue del año y Ayacucho en las camas. En la historia, una semana sin número deja a ese departamento sin color de crecimiento |
| T515 | Restando los hospitales de un departamento se puede saber que en los demás hay de 1 a 4 personas | No dice en qué hospital ni en cuántos. Ocultar el hospital más chico escondería, por ejemplo, el único de un departamento |
