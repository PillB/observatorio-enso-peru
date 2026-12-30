# 2026-12-29 · Ríos y quebradas en el mapa

Pedido: buscar ríos y quebradas en fuentes oficiales, comprobar que estén vigentes y dibujarlos. Detalle: [ríos y quebradas](../tablero/rios-y-quebradas.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El sitio ya tenía 481 cauces, solo en Memoria y solo los que nombra un registro. El mapa del Tablero no tenía ninguno | `test_el_boton_dibuja_los_rios…` |
| R1 | Ver el cauce junto al aviso del día sin que parezca otro aviso. Papeles: DOM, UX, QRE | `test_el_boton_dibuja_los_rios…` |
| R2 | Se abrieron los servicios del IGN y de la ANA y se leyó la fecha de cada uno | Sin prueba: es una lectura |
| R3 | Rutas, abajo | `test_en_el_pais_no_faltan…` |
| R4 | Objeciones, abajo | Las que se nombran |
| R5 | `build_rios_tablero.py` arma los archivos y `cauces.js` los dibuja | `test_tablero_cauces.py` |
| R6 | Cada trazo contra el límite de su departamento | `test_cada_trazo_empieza_dentro…` |
| R7 | Una descarga cortada detiene la herramienta; un archivo que no carga se dice en la página | `test_si_los_rios_no_cargan…` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| La red de la ANA | De 2018, 1 224 cursos y 279 quebradas |
| La capa de Memoria (`rios-mapa.json`) | Solo tiene los cauces que nombra un registro |
| Toda la Carta, también lo que no tiene nombre | Son 235 043 tramos: a esta escala es una mancha |
| Sumar los puntos críticos de la ANA | Su servidor corta la conexión desde la nube. Esperan a que una persona baje el archivo o la ANA permita la lectura |
| **Carta 1:100 000 filtrada por departamento y 1:500 000 para el país** | Elegida |

1. Faltan los ríos más grandes: el Amazonas o el Marañón no están en la capa de líneas. Fixed: se suman sus áreas (`test_en_el_pais_no_faltan_los_rios_mas_grandes`).
2. Un cauce encima se come el toque del departamento. Fixed: en el país no recibe toques (`test_el_boton_dibuja_los_rios…`).
3. Parece un aviso. Fixed: un azul que no es de ningún nivel, y el pie lo dice (`test_el_boton_dibuja_los_rios…`).
4. Un río que cruza un límite queda cortado con un hueco. Fixed: el punto del cruce va en los dos lados (`test_un_rio_que_cruza…`).
5. La Carta puede ser vieja. Trade-off T567.
6. El azul se pierde sobre los tonos oscuros y sobre el rojo. Fixed: cada trazo lleva un borde del color del fondo (`test_cada_cauce_lleva_debajo…`).
7. El Callao queda sin ríos visibles. Fixed: el río del límite va en los dos lados, y el Rímac y el Chillón salen de la cartografía 1:500 000 (`test_en_el_callao…`).
8. El borde del nombre tapaba medio Callao, también sin los ríos. Fixed: se limita al tamaño de la letra (`test_en_el_callao_el_nombre…`).
9. En modo sala se veían los cauces sin leyenda ni advertencia, y los nombres de provincia tapaban el departamento. Fixed (`test_en_modo_sala…`).
10. Al tocar un departamento, los cauces tapaban el color: 70 % en Lima y más de 40 % en casi todos. Fixed (`test_los_cauces_dejan_ver_el_color…`): mínimo por departamento y bordes más finos.
11. Con la letra de GitHub, más ancha, el mapa queda más bajo y en Loreto se tapaba el 47 %. Fixed (la misma prueba, con las dos letras): mínimos más altos y sin áreas sin nombre.
12. Había quebradas dibujadas como ríos. Fixed (`test_una_quebrada_no_se_dibuja_como_rio…`).

## Compensaciones

- **T567.** El IGN no publica la fecha de su Carta. Se usa por ser la red oficial más completa, y la página lo dice.
- **T568.** La capa no se actualiza sola: se vuelve a armar a mano.
- **T569.** El nombre de un cauce sale al pasar el puntero. En un teléfono o con lector de pantalla solo está el resumen del pie.
