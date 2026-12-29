# 2026-12-28 · El Asistente: a quien está en peligro, los teléfonos primero

El 25 de diciembre, a «se está inundando mi casa ayuda» el Asistente respondía «No encontré una respuesta en los datos
publicados», con una lista de índices y ningún teléfono.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Reconocía preguntas de índices (ICEN, SOI) y no lo que escribe quien tiene miedo. Tampoco sabía de lugares: a «Tarapoto» le ofrecía todo San Martín | `asistente-frases.test.mjs` |
| R1 | Meta: con peligro para la vida, los números en la primera pantalla, sin red y sin leer nada antes; con un lugar, sus avisos; y cuando no sabe, que lo diga. Puertas G1b, G4 y G6. Roles: DOM, DSV, ADV, UXA y QRE | Las de abajo |
| R2 | 680 frases escritas como escribe la gente (sin tildes, con faltas, en mayúsculas, con saludo), en grupos: unas para ajustar las reglas y otras guardadas sin mirar. Las que nadie había mirado acertaron 135 de 145 la primera vez (93 %) | `asistente-frases.json` |
| R3 | Rutas: un modelo de lenguaje (no se puede probar entero, y puede inventar un teléfono o una calma); más palabras sueltas (así falló con las tsunami); o reglas por clase de pregunta, medidas con frases guardadas. **Elegida** la tercera | `asistente-frases.test.mjs` |
| R4 | Abajo | Abajo |
| R5 | `assistant.js` se parte en `urgencias.js` (peligro para la vida), `lugar-dicho.js` (qué lugar nombró), `respuestas-avisos.js` (qué rige ahí, con la misma cuenta que Mi zona y el mapa), `respuestas.js` (índices y términos) y `texto.js` (cómo se comparan dos palabras). La caja de preguntar se queda a la vista y la respuesta nueva sale junto a ella | `test_asistente.py` |
| R6 | 60 mutaciones al azar (semilla 2815) de las 648 posibles en el JS de la rama: atrapadas 38. De las otras 22, para 13 se escribió una prueba que falla con su mutación; 2 no cambian nada visible, y quedan 7 sin prueba (una grafía rara, qué peligros van en su propia línea, un aviso próximo sin fecha de inicio, una publicación sin grupos de avisos, cuándo una frase pregunta por un lugar y la altura de la caja) | `assistant.test.mjs` |
| R7 | Sin red, con los avisos que no llegan o llegan tarde, con la letra al doble, solo con teclado, dos toques seguidos, y cada frase de peligro escrita de diez maneras | `test_en_peligro_los_telefonos_salen_sin_red_y_en_la_primera_pantalla`, `test_si_los_avisos_no_llegan_lo_dice_y_con_la_siguiente_pregunta_los_vuelve_a_pedir`, `test_con_la_red_lenta_responde_que_no_sabe_y_se_corrige_sola_cuando_llegan`, `test_con_la_letra_al_doble_se_puede_preguntar_y_leer`, `test_solo_con_el_teclado_se_pregunta_varias_veces_seguidas`, `test_dos_toques_son_una_pregunta_y_repetirla_la_responde_de_nuevo` |
| R8 | Informe en el PR. Para volver atrás: revertir el PR | Sin prueba: es un informe |

## Revisión independiente

**DOM, G4, sobre `569314500`: VETO** (cláusula 2). Con una lectura vieja se decía que ninguna fuente tenía un aviso;
«¿puedo viajar a Piura?» no decía que la lectura era vieja; sin la lista de lugares, «¿qué departamentos están en
rojo?» escondía los avisos; y varias frases de peligro recibían «No sé».

**DOM, G4, sobre `c81d00fbe` (los arreglos): APPROVE WITH CHANGES.** La misma revisión retiró el veto y pidió cuatro
cambios: un veneno que tomó otra persona se contestaba como intento de suicidio (regresión de los arreglos); «me quiero
cortar el pelo» y la pastilla de siempre, igual; frases de peligro todavía sin entender; y la línea de un lugar podía
quedarse corta de nivel. Los cuatro se corrigieron después, con pruebas en `asistente-peligro.test.mjs`. **Esos últimos
arreglos no los ha vuelto a mirar la revisión.**

**Sin corregir**: con la red lenta, los teléfonos de una frase no entendida pueden tardar hasta 6 s (la línea con 115,
116 y 113 sigue a la vista). Sin la lista de lugares, «¿qué lugares están en alerta?» no los muestra.

## Decision red team

1. Una frase de peligro que nadie pensó recibe «No encontré una respuesta». Fixed: también esa respuesta lleva los teléfonos, `asistente-frases.test.mjs`. Trade-off T266.
2. Los teléfonos salen en una pregunta tranquila («¿qué es un huaico?») y la gente deja de mirarlos. Trade-off T266.
3. Un número equivocado. Fixed: `asistente-frases.test.mjs` mira los teléfonos de las 680 respuestas: son los cuatro que ya usa el sitio y la Línea 113.
4. Dice «no hay avisos» cuando no los pudo leer. Fixed: `test_si_los_avisos_no_llegan_lo_dice_y_con_la_siguiente_pregunta_los_vuelve_a_pedir`.
5. Las reglas se ajustan a las frases de la prueba. Fixed en parte: el acierto se midió con frases que nadie había mirado. Gap: las escribieron revisores, no personas en una emergencia.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T266 | 2026-12-28 | Ante la duda, los teléfonos van primero | Salen en alguna pregunta que no era de peligro | Un número de más estorba; uno de menos puede costar una vida | Con preguntas reales, si algún día se guardan con permiso |
