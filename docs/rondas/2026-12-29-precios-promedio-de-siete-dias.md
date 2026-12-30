# 2026-12-29 · El cambio de precios comparaba un día con otro

Hallazgo 4 de Servicios de la auditoría de indicadores en el PR 234 (pillb2), confirmado por el otro equipo.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla anterior que toca: el cambio se llevó a cuatro semanas porque de un día a otro un producto salta 10 %. El salto seguía dentro: era un solo día contra otro | `test_un_salto_de_un_dia_no_mueve_el_cambio_de_golpe` |
| R1 | Meta: que el cambio diga cómo va el precio y no qué día se tomó. Roles: DOM, QRE y UXA | La misma |
| R2 | El 1/12 el limón pasó de 1,06 a 1,39 y la papa, de 2,08 a 2,43. El propio boletín trae al lado del precio su promedio de 7 días | Boletines del 28/12 y del 1/12 |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_precios.py`: promedio de los boletines de los últimos 7 días contra el de esos 7 días cuatro semanas antes. El nombre lo dice, con cuántos boletines entran en cada promedio | `test_el_cambio_compara_el_promedio_de_siete_dias_con_el_de_cuatro_semanas_antes` |
| R6 | Los bordes: el día de hace 7 y el de hace 35 no entran | `test_el_dia_de_hace_35_y_el_de_hace_siete_no_entran` |
| R7 | Con feriados quedan pocos boletines: con menos de tres no hay cambio | `test_con_menos_de_tres_boletines_no_hay_cambio` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Leer el promedio de 7 días del boletín | El de hace cuatro semanas no está guardado, y habría que volver a bajar los de dos años |
| Usar las cuatro semanas contra las cuatro anteriores, como el semáforo | Tarda más en ver una subida, y el semáforo ya lo dice |
| **Promediar los precios que ya se guardan** | Elegida. No pide nada nuevo |

1. El precio de hoy se ve igual que antes, y el cambio ya no es entre los dos números que alguien puede buscar. Fixed: el nombre de la fila dice que son promedios.
2. No sale igual que el promedio del boletín. Trade-off T516.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T516 | El promedio es de los días con boletín leído | El 29 de diciembre la papa sube 106 % con esta cuenta y 112 % con la columna del boletín |
