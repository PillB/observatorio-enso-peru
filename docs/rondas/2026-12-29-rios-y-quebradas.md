# 2026-12-29 · Ríos y quebradas en el mapa

Pedido de Marc: buscar ríos y quebradas en fuentes oficiales, comprobar que estén vigentes y dibujarlos. Detalle: [ríos y quebradas](../tablero/rios-y-quebradas.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El sitio ya tenía 481 cauces, solo en Memoria y solo los que nombra un registro. El mapa del Tablero no tenía ninguno | `test_el_boton_dibuja_los_rios…` |
| R1 | Ver el cauce junto al aviso del día sin que parezca otro aviso. Papeles: DOM, UX, QRE | `test_el_boton_dibuja_los_rios…` |
| R2 | Se abrieron los servicios del IGN y de la ANA y se leyó la fecha de cada uno | `test_los_puntos_criticos_son_los_que_cuenta_la_ana…` |
| R3 | Rutas, abajo | `test_en_el_pais_no_faltan…` |
| R4 | Objeciones, abajo | Las que se nombran |
| R5 | `build_rios_tablero.py` arma los archivos y `cauces.js` los dibuja | `test_tablero_cauces.py` |
| R6 | Los puntos contra los límites distritales y contra los cauces del IGN | `test_cada_punto_cae_en_su_distrito…` |
| R7 | Un nivel de peligro desconocido detiene la herramienta; un archivo que no carga se dice en la página | `test_si_los_rios_no_cargan…` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| La red de la ANA | De 2018, 1 224 cursos y 279 quebradas |
| La capa de Memoria (`rios-mapa.json`) | Solo tiene los cauces que nombra un registro |
| Toda la Carta, también lo que no tiene nombre | Son 235 043 tramos: a esta escala es una mancha |
| **Carta 1:100 000 filtrada por departamento y 1:500 000 para el país** | Elegida |

1. Faltan los ríos más grandes: el Amazonas o el Marañón no están en la capa de líneas. Fixed: se suman sus áreas (`test_en_el_pais_no_faltan_los_rios_mas_grandes`).
2. Un cauce encima se come el toque del departamento. Fixed: en el país no recibe toques (`test_el_boton_dibuja_los_rios…`).
3. Parece un aviso. Fixed: azul, blanco y negro, y el pie lo dice (`test_el_boton_dibuja_los_rios…`).
4. Un río que cruza un límite queda cortado con un hueco. Fixed: el punto del cruce va en los dos lados (`test_un_rio_que_cruza…`).
5. La Carta puede ser vieja. Trade-off T540.
6. El azul se pierde sobre los tonos oscuros y sobre el rojo. Fixed: cada trazo lleva un borde del color del fondo (`test_cada_cauce_lleva_debajo…`).
7. Un punto del límite sale en el departamento vecino. Fixed: 13 filas revisadas con sus coordenadas (`test_un_punto_del_limite…`, `test_un_punto_nuevo_que_se_contradice…`).
8. El Callao queda sin ríos visibles. Fixed: el río del límite va en los dos lados, y el Rímac y el Chillón salen de la cartografía 1:500 000 (`test_en_el_callao…`).
9. El borde del nombre tapaba medio Callao, también sin los ríos. Fixed: se limita al tamaño de la letra (`test_en_el_callao_el_nombre…`).
10. En modo sala se veían los puntos sin leyenda ni advertencia, y los nombres de provincia tapaban el departamento. Fixed (`test_en_modo_sala…`).

## Compensaciones

- **T540.** El IGN no publica la fecha de su Carta. Se usa por ser la red oficial más completa, y la página lo dice.
- **T541.** La capa no se actualiza sola. Un periodo nuevo de la ANA pide volver a armarla.
- **T542.** El nombre de un cauce y el detalle de un punto salen al pasar el puntero. En un teléfono o con lector de pantalla solo está el resumen del pie.
