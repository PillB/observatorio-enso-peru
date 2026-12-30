# 2026-12-29 · Ríos y vías en «Lo que viene»

Hallazgos V2, V3 y V4 de la auditoría de indicadores en el PR 234 (pillb2), confirmados por el otro equipo. Ninguna cifra ni color cambia.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla anterior que toca: el número de la capa no es el día. Por eso se buscaba hoy en las tres primeras, y el 29 de diciembre estaba en la cuarta | `test_los_km_son_los_del_dia_de_hoy_y_no_los_de_la_capa_01` |
| R1 | Meta: que dos partes de la misma pantalla no se contradigan y que cada número diga qué cuenta. Roles: DOM, QRE y UXA | Las de R5 |
| R2 | «17 departamentos con ríos en rojo» cuenta uno por un solo lugar; 11 pasan de 1 % de sus centros de salud. La tarjeta de al lado pide una de cada diez cuencas | Contado en el PR 234 |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_senamhi.py`: `vias-crecida` busca hoy en las siete capas y dice «Modelo atrasado, del 26/12». `pro_senamhi.py`: si la capa pasa del padrón, se dice en el registro. `porvenir.js`: «con al menos un centro de salud o una vía junto a un río en rojo» | `test_un_modelo_sin_renovar_da_el_dia_de_hoy_y_dice_de_cuando_es` y `test_si_la_capa_pasa_del_padron_queda_el_total_y_se_dice` |
| R6 | El borde del atraso: con un día es normal, con dos se dice, igual que en «Lo que viene» | La primera de R5, con cinco inicios |
| R7 | Si hoy ya no está en ninguna de las siete, sigue sin dato | `test_un_modelo_sin_el_dia_de_hoy_es_un_hueco` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Quitar el dato también de «Lo que viene» | Esconde un pronóstico que sí cubre hoy |
| Cambiar cuántos lugares hacen un rojo | Lo deciden los expertos: queda como pregunta |
| **La misma regla en los dos sitios, con su fecha** | Elegida |

1. El texto es largo para la pantalla de la sala. Fixed: ahí se sigue leyendo «departamentos con ríos en rojo».
2. Con la segunda capa atrasada dos días antes no se decía nada. Fixed: ahora la tercera ya sale como atrasada, igual que en «Lo que viene».

Sin cambios que cueste revertir: no hay trade-off nuevo.
