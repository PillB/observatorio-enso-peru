# «El Niño en 2027»: cuánto tarda en volver cada cosa

Ocho renglones, de lo que volvió en un año a lo que no vuelve, medidos en otros El Niño. Qué trae cada uno, la regla K28 y los cuidados están en [contrato.md](../tablero/cadenas/contrato.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca: una noticia que decía otra cosa que el cuadro oficial, y una parte vencida que detenía la página | `test_cuanto_tarda_en_volver_pasa_la_revision_hasta_su_ultimo_dia` |
| R1 | Hecho quiere decir: cada renglón dice qué volvió, en cuánto, desde cuándo se cuenta, en qué El Niño y quién lo midió, y ninguno pone fecha a este | `cadenas-documento.test.mjs`, «cuánto tarda en volver: firmado…» |
| R2 | Se buscó la cuenta oficial de cada cosa antes que la noticia. Cambió dos: la concha y la anchoveta volvieron en un año. Validación leyó la misma serie más atrás: con El Niño de 2014 a 2017, la anchoveta tardó cuatro. Después se leyó 1998 en el INEI y en la FAO: volvió al año siguiente, y va en el mismo renglón que 2023 | Sin prueba: es lectura, y las citas van en la parte |
| R3 | Lo que se pesca y se cosecha vuelve en un año si El Niño es corto, y en cuatro si se repite; todo lo que exporta el agro, los precios y los hogares pobres seguían mal a los dos o tres años; un reservorio con barro no vuelve. Los hogares estaban puestos a tres años y eran dos: el estudio cuenta el de la inundación como el primero. Lo vieron los lectores | «cuánto tarda en volver: lo que ya pasó, de lo que volvió primero…» |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | La regla K28 en la página, `vuelta.py` en el publicador y la parte, firmada con seis cambios de la validación y dos que salieron al armarla: una fuente nombraba a una persona, y «todavía» no pasa K12 | `test_sin_firma_no_sale`, `test_la_firma_vale_solo_para_el_texto_que_se_firmo` |
| R6 | 78 cambios malos a propósito en la regla, en lo que comparte con las otras y en el publicador. Dos vivían y pedían una prueba más: un «Según» a media frase y un 31 de febrero. No vive ninguno | `cadenas-documento.test.mjs`, `test_cadenas_vuelta` |
| R7 | Si no pasa la revisión, la ronda la deja fuera y el resto sale. El 1 de mayo se calla entera | `test_vale_su_ultimo_dia_y_se_calla_entera_al_siguiente` |
| R8 | Falta el dibujo | Sin prueba: lo hacen otros |

### Decision red team

1. **Se lee como lo que va a tardar esta vez.** `Fixed:` K28 rechaza «volverá», «va a» y todo año que no llegó, y cada renglón dice en qué El Niño se midió.
2. **Unos se cuentan desde el año del golpe y otros desde que El Niño empieza.** `Fixed:` cada renglón trae `desde`, y sin él no pasa.
3. **Las cosas que volvieron en un año se midieron en El Niño más cortos.** `Accepted:` lo dice `evento`. Con el índice del Banco Central, toda la pesca volvió a lo de antes a los 25 meses de empezar, igual en 1997-98 que en 2023-24.
4. **Los precios salen de un modelo y se leen como medidos.** `Fixed:` tienen que empezar por «Según» y dicen contra qué se comparan: lo que costarían sin El Niño.
5. **«Por unos años» parece que después se acabó.** `Fixed:` la frase dice «seguían ganando menos» y el estado es `sigue`.
6. **Todo el barro de Poechos parece de El Niño.** `Fixed:` la frase dice que fue 49 % de lo que entró entre 1976 y 2005.
7. **El PBI no está.** `Accepted:` el mismo estudio da −5 % a los seis trimestres y cerca de −1,5 a los nueve, con otro método casi nada, y al lado de «2,3 puntos en dos años» nadie sabría cuál creer. Lo sacó la validación.
8. **Faltan la deuda del agro, la talla de los niños y los frutales que se secan.** `Gap:` de la deuda solo hay lo que dice un proyecto de ley, y las otras dos no dicen cuánto tardó en volver.
9. **Lo que pasó no caduca, y aun así se retira.** `Trade-off T1:` el 30 de abril se lee otra vez, porque para entonces se comparará con lo de este año.
