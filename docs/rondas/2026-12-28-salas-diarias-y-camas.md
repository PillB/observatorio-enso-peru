# 2026-12-28 · Salud al día: salas diarias del CDC y camas del MINSA

Encargo del propietario: poner al día las fuentes de los indicadores, con una actualización robusta y frecuente; mostrar dengue y leptospirosis con
casos y fallecidos, las camas para dengue y las respiratorias de toda la población. Dio las direcciones de las salas y del panel de camas.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Las filas de salud iban de 9 a 23 días atrás porque se leían los PDF. Las salas interactivas del CDC ya tenían la SE 50, y las dos diarias, el corte de ese mismo día | `test_dengue_usa_la_sala_diaria_si_es_mas_nueva` |
| R1 | Meta: el dato más nuevo que la institución publica, con su fecha, y sin perder la pantalla si una fuente calla. Puertas: contrato del documento, peso, regla de 1 a 4 personas, datos personales. Roles: DOM, DSV, QRE, ARC, SEC | `test_con_las_salas_el_documento_cumple_el_contrato_y_cabe` |
| R2 | Se leyeron las cuatro salas y el panel de camas en vivo; los departamentos suman el total del país en todas | Sin prueba: son mediciones |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_salas.py` (diarreas y respiratorias), `ext_diaria.py` (dengue y leptospirosis) y `ext_camas.py`; el PDF queda de respaldo; `camas-disponibles` deja de anotarse a mano; la ingesta acepta 1,5 MB | `test_tablero_externo_salas.py` |
| R6 | 19 mutaciones escritas a mano, una por regla: con todas falla una prueba. Una (el ritmo de las salas semanales) pasaba y hoy tiene la suya | `test_nadie_esta_atrasado_antes_de_que_toque` |
| R7 | Si una sala calla, sigue la última lectura con su fecha y vence sola; si nunca respondió, entra el PDF; si vuelven a publicar el panel, se busca su número nuevo | `test_el_dialogo_sigue_al_panel_si_lo_vuelven_a_publicar` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Seguir con los PDF | Van dos semanas detrás de las salas, y el de leptospirosis tarda más de 7 minutos |
| Dengue: solo la sala diaria | No trae la población ni los años anteriores: se perderían la incidencia y el pico |
| Camas: anotarlas a mano | Un número al día que alguien tiene que recordar. El panel es público y responde en un segundo |
| **La sala más nueva, y la otra de respaldo** | Elegida. No se mezclan dos cortes en una misma cuenta |

1. Una consulta al panel podría traer más de lo que el Tablero necesita. Fixed: se arma con una lista cerrada de campos, solo cantidades de camas, y una
   prueba compara cada pedido con esa lista escrita aparte.
2. «Camas para dengue» puede leerse como todas las del hospital. Fixed: ocupadas por dengue en cualquier servicio, y aparte las de las
   unidades solo para dengue (UVICLIN), las únicas con un total propio. No se dividen entre sí.
3. De madrugada el último día trae pocos hospitales y parecería que el dengue bajó. Fixed: se usa el último día con al menos el 70 % de los hospitales de
   lo usual. Trade-off T261: un día con el 70 % todavía puede contar de menos; en los once días medidos el más bajo fue de 75 %.
4. «Respiratorias de toda la población» no existe como dato. Fixed: se da la neumonía, que sí viene en cinco grupos de edad que cubren a todos, y si
   falta uno no hay suma. Trade-off T262: por departamento solo hay la razón de menores de 5 años.
5. La última semana siempre está incompleta. Fixed: «la semana» es la última que ya tuvo siete días para completarse.
6. Un hospital que no declara se leería como cero. Fixed: Madre de Dios sale sin número y con su motivo.
7. El documento pasa de 1 MB. Fixed: la ingesta acepta 1,5 MB; una fila de la base admite 2 MB. Trade-off T263: entre la unión y la publicación del
   sitio, una lectura puede ser rechazada; queda la anterior, y la siguiente entra.
8. EsSalud y los privados no están en las camas. Gap: no hay una fuente pública; la ficha lo dice.
9. Todo se midió desde un servidor fuera del Perú, no desde las máquinas de GitHub. Gap: se comprueba en la primera lectura después de unir.
