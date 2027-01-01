# Pestaña «Combustibles», al costado de «Alimentos»

Pedido de nuestro equipo, 31 de diciembre de 2026: el visor de combustibles, completo, en el Tablero y al costado de «Alimentos». PR #572. Guía: [combustibles-visor.md](../tablero/combustibles-visor.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Lugar: menú de pantallas, después de «Alimentos», sin cuenta. Ya existe `#/publico/combustible` con emergencias y precio por provincia: esta trata del cambio y enlaza a la otra | `test_va_al_costado_de_alimentos_y_se_llega_por_el_menu` |
| R1 | Módulos chicos con las piezas del Tablero: el mismo mapa, los mismos periodos y «Personalizar». Una sola base para los cuatro plazos, el registro de OSINERGMIN al cierre de cada día | `test_los_calculos_con_node` |
| R2 | Mutaciones: 5 cambios al código, uno por regla (mínimo para titular, corte de severidad, mínimo para publicar, hueco en la línea, día de comparación). Cada uno hizo fallar al menos una prueba | `tablero-combustibles-visor.test.mjs` |
| R3 | Privacidad: con un solo establecimiento la mediana es su precio. El archivo no trae lugares con menos de 5 y la página rechaza uno que los traiga | `test_la_foto_no_deja_ver_el_precio_de_un_establecimiento` |
| R4 | Equipo rojo, abajo: siete formas de fallar | `test_un_documento_que_no_cuadra_se_dice_y_no_se_dibuja` |
| R5 | Lectura: todos los estilos en claro y oscuro, de 320 a 1920 px, letra al doble y papel. Los títulos no cambian al elegir | `test_se_lee_en_cada_estilo` |
| R6 | Cada combustible, periodo y departamento se dibujó sin error, en escritorio y teléfono | `test_cada_combustible_periodo_y_departamento_se_dibuja` |
| R7 | Los menús de las pruebas de «Alimentos» y de las cuentas ganan «Combustibles»: es lo que se pidió. El mapa del Tablero se volvió a armar con la herramienta | `test_sale_entre_las_dos_pantallas_y_se_va_y_se_vuelve_por_el_mismo_menu` |
| R8 | Lo que duele: es una foto. Al vencer dice «Atrasado» sin recargar, pero nadie la renueva todavía | `test_con_la_pestana_abierta_pasa_a_atrasado_sin_recargar` |

## Rutas que se compararon

| Ruta | Por qué no |
|---|---|
| Ampliar `#/publico/combustible` | Su módulo es el de seis temas y sus datos llegan del robot. Mezclaría emergencias, precio y cambio, y no tendría lugar propio en el menú |
| Un marco con el visor original | Repite la carga, no sigue los estilos ni «Personalizar», y complica el foco y la impresión |
| **Una subpestaña propia con las piezas del Tablero** | La elegida |

## Cómo puede fallar

1. Que un cambio de quién declara parezca un alza. Se dice en la nota y se pide un mínimo de 11 para encabezar una tarjeta.
2. Que se lea como falta de combustible. La primera línea dice que son precios declarados.
3. Que se vea el precio de un establecimiento. Mínimo de 5, comprobado en el archivo y en la página.
4. Que una foto vieja pase por actual. Cada fuente tiene plazo y dice «Atrasado».
5. Que se confundan dos fuentes. El promedio del MINEM va aparte y se dice que no se resta de la mediana.
6. Que falte un departamento y parezca tranquilo. Lleva trama y se dice cuál y por qué.
7. Que no lleguen el mapa o los límites. Se dice y las tablas siguen.

## A qué se renuncia

| Id | Decisión | Por qué | Qué lo cambiaría |
|---|---|---|---|
| T1040 | La foto no se renueva sola | El registro lo baja una persona; no hay todavía un flujo acordado que escriba este documento | Acordar quién la renueva y cada cuánto |
| T1041 | Los cortes de severidad son del equipo | Ninguna institución publica un nivel de alza para combustibles | Un nivel oficial |
| T1042 | Desde noviembre no hay cambio por provincia | Las fotos por provincia empiezan el 2 de diciembre | Volver a leer el registro para noviembre |
| T1043 | El menú de pantallas llega a su límite a 1366 px | Dos pestañas públicas entre las pantallas, como se pidió | Otra pestaña pide rediseñar el menú |

## Lo que encontraron la CI y la revisión

* **El menú se cortaba** desde 1440 px con siete pestañas y los cinco botones (4 pruebas de `test_tablero_pedido.py` y una de `test_tablero_pantallas.py`). Ahora el menú no se encoge: cede la franja de arriba, que sabe partirse en dos renglones. `test_con_todas_las_pestanas_y_botones_el_menu_no_se_corta` lo mide de 1280 a 1920 px, con las dos letras.
* **La raya que dice «hay más abajo» podía no verse.** Un separador de 1 px, si caía justo encima, la tapaba entera. Pasaba también sin esta pestaña. La raya mide ahora 2 px, y una prueba corre el pie de la caja píxel por píxel.
* **«Desde noviembre» no tiene conteo del 4 de noviembre,** y la regla de 11 establecimientos «en las dos fechas» no se puede comprobar ahí. La tarjeta se conserva, y la página, la nota y la guía lo dicen.

## Seguimiento, después de unir la pestaña

* De la propuesta de #575 se toman las validaciones de fecha, precio y conteo, y el caso sin precio del país: queda el del departamento, sin comparación ni color. No se toma la regla que vaciaba las seis tarjetas de «desde noviembre».
* En «Indicadores», con sesión y letra ancha, el menú se cortaba 13 px a 1400 px: los botones volvían a un solo renglón antes de que cupieran. Ahora siguen en dos hasta 1439 px. La prueba mide también 1400; antes saltaba de 1366 a 1440.
