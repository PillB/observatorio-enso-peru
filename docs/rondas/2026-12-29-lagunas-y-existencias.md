# 2026-12-29 · Lagunas glaciares y existencias de medicinas

**Las existencias de medicinas salieron de este cambio.** Las tablas de DIGEMID no las bajó una persona: las leyó un programa, Claude, el 27 de diciembre
de 2026 por la noche, con el navegador de una computadora del equipo, después de que el sitio rechazara la lectura desde el servidor. El dueño pide que las
baje una persona. Van en otro cambio cuando alguien las descargue y se comparen. Lo de abajo sobre existencias queda como registro.

Encargo del equipo: que el Tablero muestre la laguna que está en naranja y dónde faltan medicinas.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El INAIGEM publica el semáforo de cinco lagunas; Lazohuntay estaba 2 cm sobre su umbral crítico. DIGEMID publica existencias, pero rechaza la lectura automática | Sin prueba: es una medición |
| R1 | Meta: copiar el color del INAIGEM sin interpretarlo, y mostrar las existencias diciendo de qué mes son. Roles: DOM, DSV, QRE | `test_las_cinco_con_el_color_del_inaigem_y_su_nivel` |
| R2 | En los datos reales, dos de los tres verdes no traen nivel | `test_las_cinco_con_el_color_del_inaigem_y_su_nivel` |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_lagunas.py`, fila y capa propias; `tablero_existencias.py`, dos capas y dos tablas en Medicinas | `test_tablero_lagunas.py`, `tablero-lagunas.test.mjs` |
| R6 | Lista vacía, color desconocido, estación que falta, inactiva, nueva o sin medir | `test_si_la_lista_cambio_no_se_publica_nada` y las demás de ese archivo |
| R7 | Un documento anterior, sin lagunas, no dice que falten | `seEspera`, en `tablero-reciente.test.mjs` |
| R9 | La revisión automática y otra del equipo dejaron hallazgos ciertos: una laguna en rojo no llegaba al titular; el mapa daba verde a un departamento con una laguna sin leer; un verde cuya medición no se leyó quedaba al día; un color nuevo en una borraba las cinco; eran 502 los establecimientos sin provincia | `tablero-lagunas.test.mjs`, `test_un_verde_que_no_se_pudo_leer_no_queda_en_verde`, `test_un_color_desconocido_en_una_no_borra_las_demas` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Juntar las lagunas con «Ríos y embalses» | Otro peligro y otra escala: una laguna taparía a un río en rojo |
| Las existencias en el documento de cada hora | Pesan y no cambian en el mes. El documento ya se acerca a su tope |
| **Fila propia para las lagunas; existencias en un archivo de la página** | Elegida |

1. Un verde sin nivel tranquiliza sin medir. Fixed: se dice cuántos son.
2. Alguien puede usar el Tablero como alerta temprana. Fixed: el detalle dice que no lo es y enlaza el visor.
3. La foto de medicinas envejece. Fixed: lleva su mes. Gap: actualizarla depende de una persona.
4. Noviembre y octubre se pueden leer como una serie. Fixed: capas y tablas aparte, y se dice que no se comparan.
5. Ninguna de las dos cuenta en «Dónde coinciden». Gap: es decisión del propietario.
6. No se sabe si el INAIGEM responde desde GitHub. Gap: se verá en la primera corrida; si no responde, el Tablero lo dice.

## Unión con el arreglo de electricidad (#338) y su última revisión

| Qué | Antes | Ahora | Prueba |
| --- | --- | --- | --- |
| El diagrama del mapa del Tablero, con las letras de la CI | «Lagunas glaciares» y «Medicinas» abrían un cuarto renglón: 770 px en 768 | Más ancho para «Frente externo»: 739 px, también con letras un 3 % más anchas | `test_accesible_y_sin_desbordar` |
| «N aún sin retorno» en la tarjeta de la luz | Parecía parte de los cortes de 24 horas | «en total, N aún sin retorno». «Contando anteriores» sumaba 12 px a la pantalla principal | `tablero-cinco-temas` |
| Un corte en dos departamentos | «El número dice 1 y la fuente detalla 2» | No lo dice | `tablero-cinco-temas` |
| «Interrumpida la energía: Puente Piedra sin luz» | Transporte | Electricidad | `tablero-luz` |
| Qué significa «Sin reporte» en la luz | Negaba cortes sin retorno que el detalle lista | Dice cuáles pueden quedar | Solo texto |
| Un color alto cuya medición tenía casi 3 horas al leerse | El navegador lo daba por atrasado minutos después y salía del mapa y de la cinta | Lleva la hora de la lista del INAIGEM; la de la medición va en el texto | `test_un_color_alto_no_se_vence_en_el_navegador…` |
| Una laguna en rojo que sale de la lista, figura inactiva o no responde | Se olvidaba, y la cinta decía que no hay rojos | «Estaba en rojo», con su hora, por 72 horas o hasta un verde con su nivel; si solo queda esa memoria, la incidencia dice que falló nuestra lectura | `test_una_que_estaba_en_rojo_no_se_olvida_si_deja_de_leerse` y la siguiente |
| «Carretera Central cortada y Matucana sin luz» | Electricidad | Transporte | `tablero-luz` |
| Un apagón en rojo anotado a mano | Estaba en la cinta y el titular lo negaba | El titular lo dice; los cortes automáticos siguen sin contar | `tablero-luz` |

Alto de la pantalla principal en 1366 × 768 con la laguna en naranja, la luz y de uno a cuatro rojos: 768 en el ejemplo y con la lectura del 28 de diciembre.
Con las letras de la CI, 768 en el ejemplo y 788 a 793 con esa lectura. Para eso, en esa pantalla la tarjeta solo dice «Naranja Lagunas glaciares»: cuáles
son va en la lista. Lo que falta queda con lo que ya se pasa en `main`.

## Unión con el rediseño de los temas (#407)

| Qué | Antes | Ahora | Prueba |
| --- | --- | --- | --- |
| Dónde van las lagunas en «Cómo amaneció» | Un renglón propio en «Quebradas» | En «Movimiento en masa (huaicos)», bajo los fallecidos, con el nombre de cada una; en la sala, al lado de los fallecidos, y cuáles son va en su lista | `tablero-cinco-temas`, `test_accesible_y_sin_desbordar` |
| Alto de la pantalla con la lectura del 29 de diciembre a la 01:11 | 781 px en 1366 × 768 con las letras de la CI, y 1088 en la sala | 768 y 1080, con las dos letras | Medido a mano con esa lectura |
