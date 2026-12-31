# Alimentos al día: buscar, probar y entregar las fuentes

Para que el lector que renueve «Alimentos» no empiece de cero. Guía: `docs/tablero/alimentos-diario.md`. Aquí no cambia ninguna pantalla ni se publica
nada.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La página usa una copia hecha a mano que llega al 28 de diciembre. El limón se triplicó el 30 y la página no puede saberlo | `test_un_dia_normal_publica_todo_y_marca_el_salto_del_limon` |
| R1 | Que los 26 alimentos se renueven solos, cada uno con su fecha, lugar, nivel y unidad | `test_el_siea_trae_los_alimentos_de_la_pagina_con_su_ciudad_su_nivel_y_su_fecha` |
| R2 | Se leyeron 172 textos de boletines, 31 reportes de pesca y las tablas del SIEA de octubre a diciembre. La lista de intentos, abajo | `test_el_siea_y_los_boletines_dicen_el_mismo_precio_y_las_mismas_toneladas_de_lima` |
| R3 | Tres maneras de comparar precios, medidas en la guía: semana, cuatro semanas y mes. Se propone ordenar por cuatro semanas | Sin prueba: es de la pantalla |
| R4 | Cinco maneras de equivocarse, abajo | `test_se_retiene_lo_que_no_puede_ser` |
| R5 | Tres archivos: leer boletines, leer el SIEA y revisar el día | `test_tablero_alimentos_diario.py` |
| R6 | 15 cambios a propósito en el código: 14 hacían fallar una prueba. Faltaba la del «0.0» de PRODUCE | `test_un_cero_de_produce_es_que_no_hubo_precio` |
| R7 | Se simula una fila perdida, otra unidad, un boletín de otro día, una respuesta cortada y una fecha que no avanza | `test_una_fila_que_desaparece_se_nombra` y las que siguen |
| R8 | Faltan el lector que baja y publica, la pantalla y el aviso diario | Sin prueba: es trabajo siguiente |

## Intentos

| Intento | Qué pasó |
|---|---|
| Boletines del MIDAGRI en gob.pe | Se leen desde GitHub: ocho boletines, con 21 alimentos y un día de atraso como mucho |
| SIEA por `api.powerbi.com` y por la dirección de otra región | No respondió, y 401. La dirección correcta sale de su página pública |
| Tabla `PRECIOS_MAYO_MINO1` del SIEA | Trae las carnes y todas las ciudades, que en los boletines faltaban |
| Un mes entero de ciudades | Cortado en 30 000 filas. De a dos semanas llega completo en menos de un segundo |
| SISAP Ciudades | No conecta desde GitHub. Ya no hace falta |
| PRODUCE | Primero fallaba el certificado; con sus dos intermedios se lee |
| Toneladas por especie de pescado | Ni PRODUCE ni el boletín de aves las dan por día en números; el boletín mensual de PRODUCE sí, por mes |
| EMMSA y la agencia agraria de Puno | La primera responde y no se analizó; la segunda publica de forma irregular |

## Cinco maneras de equivocarse

1. Tomar el salto del limón por un error y esconderlo. Fixed: se publica y se marca.
2. Publicar un alimento menos sin decirlo. Fixed: sigue con su fecha y se avisa.
3. Dividir los huevos entre 14. Fixed: el boletín de huevo confirma que ya es por kilo.
4. Creer que las ciudades llegan al mismo día. Fixed: `ultimo_por_ciudad`.
5. Que el resumen y los boletines se equivoquen igual, porque salen de la misma institución. Trade-off: comparar dos documentos descubre una mala lectura, no un mal dato de origen.
