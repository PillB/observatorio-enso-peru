# 2026-12-31 · Los textos del Tablero, para quien lee la cifra

**Pedido.** Abrir todas las ventanas de los indicadores y sacar el texto para programadores o sobre el propio proyecto («el equipo todavía no los aprueba»), que va en un documento de GitHub;
empezar con mayúscula los títulos y las oraciones; y poner al lado de cada variación contra qué se compara, como «5 % (vs semana anterior)».

**Lo que se encontró**, abriendo todas las ventanas y las diez páginas públicas con un navegador:

| Lo que se leía | Qué se hizo |
|---|---|
| «Umbrales propuestos. Los calculamos nosotros y el equipo todavía no los aprueba», y dos párrafos de percentiles y juicios al pie | «Qué es bajo, medio y alto. Es un criterio del equipo, no un aviso oficial». El sustento está en `docs/tablero/umbrales/sustento.md` |
| «Es una propuesta que el equipo todavía no acuerda», «De dónde sale: … Falta que los expertos decidan otro», «Sin color: nadie fijó un corte» | «Es un criterio del equipo, no un aviso oficial» y «Sin color: no tienen un nivel de alerta». El porqué de cada corte está en `docs/tablero/umbrales/semaforo.md` |
| «no respondió (HTTP 503)», «en esta corrida», «nuestro robot», «corrida: ayer 19:00» | «no respondió», «Desde entonces no llegaron datos nuevos», «calculado: ayer 19:00» |
| «Orden provisional: falta el resultado de la votación de los especialistas»; señales del océano «Borrador», «Sin clasificación en la política experta», «Regla sin aplicar» | «El orden es un criterio del equipo, no una lista oficial»; «Del equipo», «Sin color: no quiere decir normal» |
| «magnitud para el umbral: 20 %» | «cuenta como 20 %» |
| «casos de dengue», «acumulado · corte 16 dic», «la última termina el mié 6», «más de 20 mm…» | Con mayúscula al empezar el renglón |
| «+8 %», «+39 % en 2 sem al 12 dic», «+38 % en Lima», «6564 t −6 %» | «+8 % (vs semana anterior)», «+39 % vs. 2 sem. antes, al 12 dic», «+38 % en Lima vs. 4 sem. antes», «−6 % vs. 2025» |

**Se queda a la vista** lo que cambia cuánto pesa una cifra: de qué fecha es, quién la da, que es un mínimo, que falta un dato, que el nivel es del equipo y no oficial, y que algo es una proyección.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyeron las ventanas, los globos de ayuda y las páginas públicas de una pantalla con todos sus datos | Sin prueba: es lectura |
| R1 | Meta: ninguna ventana habla del proyecto, ningún renglón empieza con minúscula y ningún cambio va sin su referencia | `test_ninguna_ventana_habla_del_proyecto_ni_empieza_con_minuscula` |
| R2 | Ya existían la cuenta de los umbrales (`genera.mjs`) y la frase con mayúscula por estilo (`.tb-frase`) | Sin prueba: es lectura |
| R3 | Dos rutas por parte, en la tabla de abajo | `lo escrito en los cuatro archivos es lo que sale de la cuenta` |
| R4 | Equipo rojo, en la otra tabla | Las de su fila |
| R5 | Los textos en su módulo, la mayúscula en `tablero.css` y los dos documentos, que escribe `genera.mjs` | `ningún indicador de la página ni del Tablero queda sin umbral ni sin sustento` |
| R6 | Las once páginas públicas, con sus partes plegadas abiertas | `test_la_pagina_publica_de_cada_tema_tampoco` |
| R7 | Cada periodo, con lo que compara de verdad | `test_cada_porcentaje_de_cambio_dice_al_lado_contra_que` |
| R8 | Informe en la PR | Sin prueba: es un informe |

## Rutas

| Ruta | Por qué no |
|---|---|
| Borrar el sustento | Quien revisa los cortes lo necesita: pasó entero a dos documentos, y una prueba falla si no son los de la cuenta |
| Plegarlo en la ventana, con «Ver el sustento» | Seguiría siendo texto sobre el proyecto en la pantalla, que es lo que se pidió quitar |
| Escribir cada texto con mayúscula en su módulo | El mismo texto sigue a otra palabra en otro sitio («3 casos de dengue»): habría que llevar dos, y lo que manda cada fuente seguiría en minúscula |
| **La mayúscula por estilo, `::first-letter` en lo que empieza un renglón** | El texto guardado sigue en minúscula |

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| Al quitar el aviso, un nivel del equipo se lee como oficial | Fixed: cada ventana dice «no un aviso oficial», y si el nivel sí es oficial lo dice. `la ventana dice los tres niveles, dónde está hoy y que no son oficiales, y no cuenta cómo va su aprobación` |
| Un texto nuevo vuelve a traer estas notas | Fixed: `test_ninguna_ventana_habla_del_proyecto_ni_empieza_con_minuscula` abre todas las ventanas |
| Todos los cambios dicen «vs semana anterior» aunque comparen otra cosa | Fixed: cada texto toma la referencia de su propia cuenta. `cuánto creció dice hasta qué día, que no es el de la semana del renglón, y no se afirma un cambio con pocos casos` |
| Al quitar el código técnico se pierde un paréntesis que sí importa, como la fecha del último dato | Fixed: `el motivo se lee sin el código del robot, y lo demás que va entre paréntesis se queda` |
| Sin la fecha, «+39 % vs. 2 sem. antes» se lee como lo de la última semana | Lo halló la revisión de otra sesión. Fixed: `test_la_tarjeta_dice_hasta_que_dia_se_compara_una_enfermedad` |
| Un iPhone con Safari 16.3 no entiende la expresión que separa la fecha, y la página no abre | Pasó en la primera vuelta. Fixed: `test_ab_session_and_map_phase_with_node` |
| Con mayúsculas y referencias la pantalla se desborda | Pasó en la primera vuelta, en 27 tamaños y periodos. Fixed: las referencias van cortas, y en una pantalla de menos de 1100 px de alto «al 12 dic» se lee «al 12». `test_con_un_dia_de_verdad_la_pantalla_entra_en_cada_periodo` |
| El mismo cambio sale dos veces en un número que eligió la persona, en su renglón y al lado de la flecha | Fixed: `el cambio de la semana dice contra qué se compara, y no sale dos veces en una enfermedad que eligió la persona` |
| Con el control de «Cuánto texto» (#591), al quitar palabras se va contra qué se compara, o cuántos ríos llegaron a rojo | Pasó al unir las dos ramas: «Con detalle» dejaba «Alimentos: +38 %» solo, y lo esencial y lo breve callaban «12 llegaron a rojo y 13, a naranja». Fixed: `un renglón dice contra qué se compara en los cuatro niveles`, `lo que cambia qué quiere decir la cifra se dice siempre` y `test_cada_porcentaje_de_cambio_dice_al_lado_contra_que`, en los cuatro niveles |
| Con la letra de GitHub, más ancha, el renglón del dengue pasa a otra línea y la portada crece 9 px | Pasó en la CI de la segunda vuelta. Fixed: los espacios de ese renglón van más juntos. `test_con_lo_que_va_hasta_hoy_la_pantalla_entra` |

## Lo que se cede

| N.º | Fecha | Decisión | Qué se pierde | Por qué | Cuándo revisarla |
|---|---|---|---|---|---|
| T1840 | 2026-12-31 | El sustento de cada corte sale de la pantalla y va a dos documentos | Quien lee la cifra ya no ve ahí con qué se decidió, ni que falta aprobarlo | Es lo que se pidió; queda «criterio del equipo, no un aviso oficial» | Si alguien del equipo pide verlo desde la ventana |
| T1841 | 2026-12-31 | La mayúscula va por estilo | El texto guardado y el que oye un lector de pantalla siguen en minúscula | El mismo texto sirve en mitad de otra frase | Si se exportan estos textos |
| T1842 | 2026-12-31 | El código del error solo queda en los datos | En la pantalla no se distingue un 404 de un 503 | A quien lee le basta con que no respondió | Si quien arregla las fuentes lo pide ahí |
| T1843 | 2026-12-31 | Las comparaciones por periodo siguen abreviadas, «vs. sem. antes» | No dicen «semana anterior» entero | Junto a una cantidad y su porcentaje, entero pasa a otro renglón | Con la próxima revisión de las tarjetas |
| T1844 | 2026-12-31 | En una pantalla de menos de 1100 px de alto, la fecha hasta la que se compara una enfermedad va sin el mes, y la de las camas con dengue solo en su ventana | El mes sale del renglón o del periodo; en las camas queda la hora del dato | Con el mes, 7 tamaños se desbordaban | Si la tarjeta gana un renglón |
