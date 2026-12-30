# Cuatro peligros que la fuente daba y la página callaba

30 de diciembre de 2026. El dueño pidió comprobar que cada mapa y cada gráfico muestre los números de sus datos. Se comparó lo que dibujaba
un navegador a las 16:30 con lo que respondieron el SENAMHI y la SUNASS a la misma hora. Cuatro páginas públicas dejaban fuera un peligro.

| Página | Qué decía | Qué dice la fuente (SENAMHI leído otra vez a las 16:57) | Causa |
|---|---|---|---|
| Datos públicos, Agua | Piura e Ica en blanco, igual que un departamento sin cortes | La EPS Grau no anota en el registro de la SUNASS desde el 11 de diciembre y EMAPICA, desde el 15: no se sabe | `cortes.js` quitaba las filas sin dato de la lista y del mapa. La tarjeta de Servicios sí lo decía |
| Noticias, aviso rojo de lluvia de 24 horas | «Piura, Lambayeque, Cajamarca y Tumbes» | También La Libertad: el nivel 4 cubre el 78 % de Sayapullo. La portada, el mapa y el Boletín sí la ponían en rojo | El texto quitaba los departamentos con menos del 3 % del área del aviso, y el mapa pinta con otra regla |
| Mapa de alertas y Mi zona, quebradas | 600 distritos en naranja y 600 en amarillo; 140 en rojo | 641, 906 y 141. El rojo que faltaba es Santa Cruz de Toledo (Cajamarca) | Un tope de 600 por aviso, sin decirlo, y un nombre que el SENAMHI corta («SANTA CRUZ DE TOLED») |
| Portada, incendios forestales | «Peligro muy alto: Callao, Ica y Lima» | Lima y Callao también en «extremo» | Los dos niveles son rojos, y quedaba el primero de la lista |

El Tablero tenía el mismo fallo de nombres: Quisqui (Kichki), en Huánuco, con aviso amarillo de quebradas, contaba en el total y se pintaba «sin aviso».

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | «ANCO_HUALLO» ya había contado en el total sin pintarse, el 29 de diciembre: se arregló ese nombre y no la forma de leerlos. Las PR abiertas no tocan esto; la #512 cambia otras líneas de `cortes.js` | `test_un_distrito_escrito_de_otra_forma_por_el_senamhi_tiene_su_codigo` |
| R1 | Que la página nunca calle lo que su dato sabe, ni pinte como calma lo que no se sabe | «donde la empresa dejó de anotar, las dos pestañas dicen que no se sabe» |
| R2 | La capa del SENAMHI y el registro de la SUNASS, leídos ese día. Los avisos por condado del NWS y Meteoalarm dan a la unidad el peor nivel que la toca (`docs/niveles-de-aviso.md`): el texto usa ahora esa regla | `test_el_aviso_rojo_nombra_todos_los_departamentos_que_alcanza` |
| R3 | Texto del aviso: bajar el 3 % a otro número (siempre habrá un departamento chico fuera), usar solo la regla del mapa (quitaba a Ica y a Tacna de un aviso de incendios hecho de trozos sueltos) o las dos juntas, que solo suman. Elegida la última | `test_a_named_department_never_drops_out_of_a_drawn_warning` y `test_rain_warning_polygons_are_split_among_departments` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | Un solo lector de nombres (`Gazetteer.district_in`) para el sitio y el Tablero; los distritos de un aviso van sin tope; la vista de Agua dice de quién no se sabe, arriba, en la lista y con la trama del mapa; la portada se queda con el peligro más alto | `test_cada_grafia_oficial_de_un_distrito_llega_a_su_codigo` y «en el mapa de cortes, lo que no se sabe lleva la trama y su nombre, y no el fondo de los que no tienen» |
| R6 | Las diez pruebas nuevas fallan con el código anterior. Los departamentos esperados se midieron con otro programa, punto por punto sobre los límites del INEI, sin usar el del sitio: 5 en el nivel 4 de ese día y 20 en el nivel 2 archivado | `test_un_aviso_que_alcanza_a_todos_los_distritos_se_publica_entero` |
| R7 | Deriva: las 1891 grafías del INDECI pasan por los dos lectores. Se simuló que cada serie por departamento dejara de llegar para Piura, y se miró si «Detalle» lo decía: Agua, vías y luz callaban, y de las tres hoy solo Agua puede faltar en un departamento. Vías y luz llegan enteras o no llegan | `test_cada_grafia_oficial_de_un_distrito_llega_a_su_codigo` |
| R8 | Este documento. Volver atrás: revertir el commit | `test_cada_ronda_de_docs_rondas_dice_con_que_se_probo` |

## Decision red team

1. Una astilla en el borde nombra a un departamento que no toca. Fixed: cuenta desde el 5 % de un distrito (`test_una_astilla_en_el_borde_no_nombra_a_un_departamento`).
2. Un nombre cortado sirve para dos distritos. Fixed: solo vale si en su provincia es el único (`test_un_nombre_cortado_que_sirve_para_dos_no_se_adivina`).
3. La empresa calla y a la vez hay un corte leído ahí. Fixed: gana el color del corte («un departamento sin registro y con un corte leído lleva el color del corte»).
4. Los dos niveles de incendios llegan en otro orden. Fixed: «con dos rojos de incendios en un departamento, dice el más alto, en cualquier orden».
   Un segundo revisor vio que así se perdía el plazo del otro: con «muy alto» desde el lunes y «extremo» desde el miércoles, decía solo el miércoles.
   Fixed: van los dos donde el menor empieza antes o termina después («el nivel más alto no se lleva los días en que solo rige el otro rojo»).
5. Cambia el título de un aviso vigente, y su clave sale del título. Trade-off T831.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T830 | 2026-12-30 | Los distritos de un aviso van todos | `feed.json` crece unos 17 kB de 640 | Un distrito que falta se lee como que no tiene aviso | Si el archivo pasa de 1 MB |
| T831 | 2026-12-30 | El texto nombra más departamentos: el nivel 2 pasa de 9 a 24 | El título es menos preciso («y 18 departamentos más»), y el aviso vigente al publicar puede salir como nuevo una vez | La lista completa va en el resumen y en el mapa. Pasa igual cada vez que el SENAMHI cambia una cifra del título | Si alguien lo confunde con otro aviso |
| T832 | 2026-12-30 | Piura e Ica no llevan color en Agua | No se ve como crisis aunque lo sea | Sin registro no hay horas ni conexiones. Lo dice arriba, con su fecha | Cuando la empresa vuelva a anotar |

## Sin comprobar

- El Tablero con cuenta no se abrió: se dibujó con su código y los datos del día.
- Otras faltas que salieron en la misma revisión y no tocan un peligro público van en otra PR.
