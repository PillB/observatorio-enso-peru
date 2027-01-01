# 2027-01-01 · Las camas de EsSalud, y qué se sabe de las clínicas

**Pedido.** La capacidad instalada de EsSalud y de las clínicas privadas: buscar si alguna fuente la da y, si se puede leer, agregarla.

**Qué entra.** La fuente `essalud-camas`: de cada departamento y del país, las camas de hospital de EsSalud y cuántas estuvieron ocupadas en promedio en el último mes publicado. En noviembre de
2026, 8 017 de 9 156. La tarjeta que la muestra va en otro cambio. De las clínicas no hay una cuenta de camas que se pueda leer: las rutas están en [externo.md](../tablero/externo.md).

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | La ronda del 28 de diciembre anotó que no había una fuente pública de camas de EsSalud. Sí la hay, en gob.pe, desde hace años | `test_las_camas_de_noviembre` |
| R1 | Meta: la cifra del último mes, con su mes y su total, por departamento, y que siga la anterior si la nueva falla. Roles: DOM, DSV, QRE, ARC | `test_la_ficha_dice_de_que_mes_es` |
| R2 | Se abrieron el libro de noviembre de 2026 y el de 2023, el RENIPRESS de diciembre, el F500.2, REUNIS, el anuario y el boletín de SUSALUD y el compendio del INEI | `test_las_camas_de_noviembre` |
| R3 | Rutas, abajo | `test_una_red_que_cruza_departamentos_se_reparte_por_hospital` |
| R4 | Objeciones, abajo | `test_un_libro_que_cambio_no_da_camas` |
| R5 | `ext_essalud.py`, con su ritmo y su ficha en el catálogo | `test_el_robot_la_lee` |
| R6 | 16 cambios puestos a propósito, uno por regla. Uno, no mirar el total del país, no lo veía ninguna prueba: hoy sí. Leído en vivo desde un servidor fuera del Perú: los 26 lugares | `test_un_libro_que_cambio_no_da_camas` |
| R7 | En enero la página del año nuevo puede estar vacía; un hospital nuevo no tira la lectura; un libro roto deja la cifra anterior con su fecha | `test_en_enero_la_pagina_del_anio_nuevo_puede_no_tener_libro` |
| R7 | Sus páginas se miran cada 12 horas y no en cada corrida; si fallan, sigue el libro anterior y la falla se dice en cada corrida | `test_sus_paginas_se_miran_cada_12_horas` |
| R7 | La revisión de Codex vio que una corrección del lector no llegaba al libro ya guardado: ahora se guarda la huella de quien lo leyó | `test_si_cambia_el_lector_el_libro_se_vuelve_a_leer` |
| R8 | Este registro. Sin revisar por DOM, DSV, QRE ni ARC | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Repartir por red asistencial | La de Lambayeque tiene 52 camas en Cajamarca y La Libertad, y 783 de las de Lima están en el Callao |
| Repartir por el código RENIPRESS | El libro no trae el código, y cruzar por nombre falla: 17 de los 102 están escritos de otra forma |
| **Por red y, en las cuatro que cruzan, por hospital** | Elegida. Lo que no se reconoce se avisa y no se adivina |

1. Se lee el mes de al lado. Fixed: la hoja de días cama trae diciembre antes que noviembre; la columna se busca por su título, y las camas se comparan con los días cama.
   `test_el_mes_se_busca_por_su_titulo`.
2. Se suma con las camas del MINSA, que son de esta mañana. Fixed: es otra fuente y otra familia, y su nombre dice el mes.
3. Un hospital nuevo de Lima se pone en el Callao o al revés. Fixed: cuenta para el país y se avisa. `test_un_hospital_nuevo_en_lima_cuenta_para_el_pais_y_se_avisa`.
4. La cifra es preliminar y EsSalud la corrige. Trade-off T1850.
5. El RENIPRESS anota como privado al hospital Barton, que es de la red de EsSalud: si un día hay camas de clínicas, contaría dos veces. Gap: el Kaelin puede estar igual y no se comprobó; se revisa
   el día en que exista esa fuente.

| N.º | Fecha | Qué se acepta | Qué cuesta | Por qué | Cuándo se revisa |
|---|---|---|---|---|---|
| T1850 | 2027-01-01 | Se publica la cifra preliminar del mes | Puede cambiar unas camas cuando EsSalud saca la definitiva | La definitiva de 2025 salió en marzo de 2026: esperar dejaría el dato con un año de atraso | Si la preliminar y la definitiva se apartan más de 2 % |
| T1851 | 2027-01-01 | El plazo de 62 días sale de una sola edición (noviembre, subida el 11 de diciembre) | Si EsSalud suele tardar más, saldrá «atrasada» sin estarlo | No hay un historial de las fechas de subida | Con tres ediciones más |
| T1852 | 2027-01-01 | El documento de un día archivado puede pesar 600 kB en la prueba; antes, 580 | 9 kB más en cada lectura | Son 26 filas sin nada que recortar, y la ingesta acepta 1,5 MB | Si pasa de 600 kB |
