# 2026-12-30 · El porcentaje de camas libres, y dos enfermedades menos en la tarjeta

El equipo de Mirloct pidió tres cosas para «Cómo amaneció»: ver qué porcentaje de camas queda libre, confirmar que el total de dengue cuenta también los
probables, y dejar la neumonía y la diarrea fuera de los números grandes.

| Lo que se comprobó | Resultado |
|---|---|
| Dengue, sala del CDC leída el 30 de diciembre, corte 29 | 57 852 confirmados + 67 444 probables = 125 296, lo mismo que muestra el Tablero |
| Camas libres en la tarjeta del 30 de diciembre | 3781 de 13 873: 27 % |
| Libres solo para dengue, ese día | 177 de 840: 21 % |
| Camas libres sumadas hospital por hospital, panel del MINSA del 29 | 4043 de 14 884: 27 % |

Las cifras del 30 se releyeron del panel del MINSA, con su corte de las 09:05, y son las mismas que mostró el Tablero. Los 25 departamentos suman esas
3781 y 13 873.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se releyó la sala del CDC y se sumaron las camas por hospital | Las cifras de arriba |
| R1 | Meta: que el porcentaje se lea sin abrir nada, y que nada en rojo cuente sin estar a la vista. Roles: DOM, QRE | Las de R5 y R6 |
| R2 | La tarjeta ya recibía las camas libres y el total: faltaba dividir. En un periodo, la historia trae cuántas camas había cada día. Cada número con corte cuenta en el color aunque no se vea | `en un periodo, las camas dicen qué parte estuvo libre en promedio` |
| R3 | Neumonía y diarrea: quitar solo el número, o también su parte en «En rojo» y en el color. **Elegida:** todo junto | Abajo |
| R4 | Seis objeciones, abajo | Abajo |
| R5 | «27 % de 13.873» en las dos tarjetas de camas. En un periodo, «28 %, prom.»: el promedio de cada día | `camas: cuántas quedan y de cuántas`, `en un periodo, las camas dicen qué parte estuvo libre en promedio` |
| R5 | Neumonía y diarrea pasan a lo que se ve al abrir el tema. Se pueden elegir en «Personalizar» | `la neumonía y la diarrea van solo en el detalle` |
| R6 | El mapa «Dónde coinciden» tampoco cuenta la diarrea: mide cada tema igual que su tarjeta | `coinciden: lo que no tiene nivel oficial suma lo que dice su bandera` |
| R7 | Tarjetas y sala, en cinco tamaños | `test_las_enfermedades_guardan_su_forma`, `test_las_cifras_van_a_plomo_y_nada_se_encima` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

1. ¿Un brote de diarrea después de una inundación pasaría sin verse? En la tarjeta, sí: es lo que se paga. Mitigado: el globo del color dice «No cuentan:
   van solo en el detalle», con el color de cada una y en cuántos departamentos está en rojo. Al abrir el tema se ven enteras.
2. ¿Y si quedara en la cuenta pero no en la tarjeta? Rejected: «4 de 7» contaría algo que nadie ve, y un tema podría ponerse rojo sin decir por qué.
3. ¿Quien ya las tenía elegidas? Fixed: «Personalizar» guarda los cuatro números aunque la persona cambie uno solo, y no se sabe si las quería. Vuelven a
   los de siempre y puede ponerlas de nuevo. Elegirlas no cambia el color del tema.
4. ¿El porcentaje puede prometer camas de más? Fixed: se redondea hacia abajo, y lo que no es cero no se dice cero.
5. ¿Se lee como todas las camas del país? Son las del MINSA y de los gobiernos regionales. La ventana lo dice. Accepted.
6. El porcentaje compara con las camas que declararon ese día: si un hospital no informa, sale de las dos cifras. Accepted.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T780 | Neumonía y diarrea van solo en el detalle: ni número, ni «En rojo», ni color del tema | Un alza de diarrea no se ve sin abrir el tema o su globo |
| T781 | El mapa «Dónde coinciden» deja de contar la diarrea | Un departamento con solo diarrea en rojo sale más claro que antes |
| T782 | El porcentaje de camas libres va junto al total, redondeado hacia abajo | 27,9 % se lee 27 % |
| T783 | En un periodo, el porcentaje es el promedio de cada día, y no el de hoy | Puede no coincidir con el de «Hoy» |

En un celular, la tarjeta más corta dejó el botón de «Inundación pluvial» medio tapado por la barra flotante de «Comparar diseños», a mitad de la página:
al deslizar queda libre. La prueba de accesibilidad mira ahora el final de la página, donde lo tapado ya no se puede destapar.
