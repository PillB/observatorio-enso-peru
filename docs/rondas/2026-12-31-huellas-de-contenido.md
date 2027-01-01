# Huellas: cuándo comparar el archivo y cuándo lo que dice

Pedido del dueño (31-12-2026): las pruebas que comparan el hash de un archivo se rompen con un cambio de formato o una nota; donde se
pueda, comparar el contenido, y decir dónde el hash exacto sigue siendo lo correcto.

## Qué hay

Se leyeron los registros de 296 trabajos de GitHub que fallaron entre el 3 de octubre y el 31 de diciembre (hay otros 65, casi todos del sitio anterior,
que ya no tienen registro).

| Dónde | Qué compara | Fallas en el CI | Qué se decidió |
|---|---|---|---|
| Lector del ENFEN, lector del COEN y cuenta del SINADEF | Los bytes de sus programas, para volver a leer si cambian | Ninguna. La prueba del SINADEF exigía que un comentario cambiara la huella | **Contenido**: lo que hace el programa, sin comentarios ni docstrings |
| Fuentes de la Memoria (`build_historico`) | El archivo bajado con `fuentes.json` | No corre en el CI: detiene a quien construye | **Contenido** en los ZIP; el resto, igual |
| Texto del revisor (`test_review_roles.py`) | Una huella escrita en la prueba | Ninguna | **Exacta**, sin contar espacios. Ahora dice qué hacer |
| `n8n/dist` al día (`build.mjs --check`) | El texto entero con lo que se genera | 10, por no volver a generarlo; ninguna por formato en los registros leídos | **Exacta**: es el archivo que se importa a mano |
| Versión de cada flujo de n8n | El código de sus nodos | Ninguna | **Exacta**: 0 de 13 cambios de versión fueron solo de comentarios |
| Kit del recolector, copias de n8n y del Perú, subidas, robots, radar, tormentas, partes de noticias | El SHA-256 de cada archivo | Ninguna | **Exacta**: prueban que nada se cortó ni se alteró |
| Huella del formato de cada fuente (`format-drift`) | Cabeceras y columnas, no el archivo | Un aviso en total, en octubre | Ya es de contenido |

Las pruebas que sí se rompieron con datos que cambian solos no usaban hashes: escribían lo medido un lunes (rutas del registro, páginas del
Perú, IMARPE: 25 fallas entre octubre y diciembre). Ya comprueban la regla y no el valor de ese día.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El comunicado N° 22-2026 siguió mal leído una semana porque nada notaba que el lector había cambiado. Esa protección no se puede perder | `test_una_correccion_de_cualquier_programa_del_lector_cambia_su_huella` |
| R1 | Que un comentario no obligue a leer todo otra vez y que cualquier corrección sí. Puertas: DOM, DSV, SEC, PRL, ARC, QRE | `test_un_comentario_o_un_docstring_no_obliga_a_leer_todo_otra_vez` |
| R2 | El ZIP de DesInventar bajado el 31-12-2026 trae la fecha de ese día en todos sus archivos y otro SHA-256 que el del 26-10 (`e85c16f8…` y `9b462f09…`). [`ast`](https://docs.python.org/3/library/ast.html): el árbol no guarda comentarios | `test_un_zip_vuelto_a_armar_con_los_mismos_datos_no_detiene_la_construccion` |
| R3 | Rutas: quitar comentarios con una expresión regular (se equivoca con un «#» dentro de un texto); `ast.dump` (Python 3.13 escribe distinto lo vacío); un número de versión a mano (se olvida, y es el error del N° 22). Se eligió recorrer el árbol: da lo mismo en 3.11, 3.12 y 3.13 | `test_otra_version_de_python_no_cambia_la_huella` |
| R4 | Cada clase de cambio en un programa y en un ZIP, y lo que se parece a un cambio y no lo es | `test_cada_clase_de_cambio_en_el_programa_se_nota` |
| R5 | `enso/huella.py`, que usan los tres lectores y `finish` | `test_huella.py` |
| R6 | 17 mutaciones; la copia sin tocar pasaba. 16 se detectaron; la otra era un separador que no hacía falta, y se quitó. En los commits guardados, 2 de 15 cambios de `reports.py` eran solo de comentarios | `test_huella.py` |
| R7 | Si mañana un lector decide algo con `__doc__`, la huella no lo vería | `test_ningun_programa_con_huella_usa_su_docstring_al_correr` |
| R8 | Regla nueva en AGENT.md, sección 3. No revisado por un rol separado | Sin prueba: es el informe |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| Una corrección del lector no cambia la huella y el sitio sigue con la lectura mala | Fixed: `test_una_correccion_de_cualquier_programa_del_lector_cambia_su_huella`, en cada programa de cada lector |
| Un ZIP con una ficha cambiada pasa por igual | Fixed: `test_un_zip_con_otros_datos_detiene_la_construccion_y_no_toca_el_manifiesto` |
| El manifiesto de hoy no tiene la huella del contenido, y se da por igual lo que no se sabe | Fixed: `test_sin_la_huella_del_contenido_anterior_se_detiene` |
| Actualizar Python cambia todas las huellas | Fixed: `test_otra_version_de_python_no_cambia_la_huella` |
| Un ZIP con dos XML cambia de orden: se lee otro y la huella es la misma (lo encontró Codex en el PR 613) | Fixed: `test_un_zip_sin_un_unico_xml_no_se_lee` |
| Alguien usa esta huella donde importa que el archivo no se haya tocado | Trade-off T1912 |

## Compensaciones

| N.° | Decisión | Costo | Por qué se acepta |
|---|---|---|---|
| T1910 | Las tres huellas cambian una vez al publicar esto | Una relectura del comunicado y de los reportes del COEN, y una cuenta entera del SINADEF (690 MB) cuando la Mac actualice el kit | Es lo mismo que pasa hoy con cualquier edición de esos programas |
| T1911 | El primer DesInventar que se baje se detiene una vez más | Hay que aceptarlo a mano, o esperar la cosecha, que lo anota | Nadie guardó qué traía el ZIP del 26-10; darlo por igual sería inventarlo |
| T1912 | Las dos clases de huella conviven | Quien agrega una tiene que elegir | La regla de AGENT.md dice cuál: exacta para probar que nadie lo tocó; de contenido para saber si cambió algo que importa |
