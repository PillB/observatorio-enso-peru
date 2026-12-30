# Los efectos de «Personalizar»

Pedido del propietario del 30 de diciembre de 2026: usuarios sugirieron animaciones, brillos y «rituales» para mostrar lo que se actualizó
y llamar la atención sobre los cambios importantes, también en el mapa. Van en «Personalizar», grupo «Efectos», apagados de siempre.

## Qué se puede prender

| Efecto | Qué hace | De dónde sale la idea |
|---|---|---|
| Brillo en lo que cambió | El número brilla 2,6 segundos y queda con un borde punteado 15 minutos. Los fallecidos no brillan: solo el borde | El resplandor que explica un cambio después de hacerlo (Baudisch 2006) |
| Onda en el mapa | El departamento que cambió de color o de intensidad, en la capa que se mira, late dos veces y conserva su borde 15 minutos | Mapas animados: tamaño y color juntos se notan más que el color solo (Cybulski 2018) |
| Rojo nuevo hasta que lo vea | Lo que pasa a rojo late tres veces y queda marcado hasta «Visto», o hasta que deje de estar en rojo | Las salas de control, donde alguien reconoce cada alarma |
| Repaso de novedades | Una barra pasa una por una lo que cambió: «31, antes decía 23» | El resumen de turno de los juegos de estrategia |
| Latido de cada lectura | Una línea arriba se enciende un segundo con cada lectura | El latido de los monitores. Si se corta la lectura, deja de latir |
| Más marcados | Bordes y brillos más gruesos | Para un televisor o para quien ve menos |

«Ver un ejemplo» los muestra en una cifra de la ventana, que dice que es un ejemplo. En la pantalla nunca se finge un cambio.

## Las reglas

1. **Sin movimiento gana siempre**: el pedido del equipo (`prefers-reduced-motion`) y `data-quieto="si"`. Quedan el borde, la barra y la voz.
2. **Nada se mueve más de cinco segundos ni late más de una vez por segundo.** WCAG 2.2.2 pide un botón para lo que pasa de cinco segundos, y
   2.3.1 prohíbe más de tres destellos por segundo.
3. **Nunca más de cinco números a la vez** (`TOPE`), ni más de cinco departamentos. Los demás llevan solo su borde.
4. **El número cambia en el acto.** No rueda del viejo al nuevo: en el camino mostraría cifras que nadie publicó.
5. **No dice «subió» ni «bajó»**, sino qué se leía antes: una cifra también cambia porque su fuente la corrigió o empezó otra semana.
6. **Color propio**, turquesa: ni del semáforo, ni de la escala del mapa en claro, ni el morado de lo elegido. Y nunca solo: hay borde y palabras.
7. **Cambiar de capa, de periodo, o entrar y salir no es una novedad.** Se compara el dato, y no el dibujo, que se rehace cada minuto.
8. **Nada se guarda** salvo qué efectos están prendidos. Lo que se leía antes vive en la memoria de la página y se borra al salir.

## Lo que dice la investigación

| Fuente | Qué halló | Qué se hizo |
|---|---|---|
| [Bartram, Ware y Calvert, 2003](https://www.interruptions.net/literature/Bartram-IJHCS03.pdf) | El movimiento se nota casi siempre en la periferia; un cambio de color se pierde el 24 % de las veces lejos del centro. Lo que viaja por la pantalla es lo que más distrae | Movimiento lento y en su sitio; nada viaja |
| [Heer y Robertson, 2007](https://homes.cs.washington.edu/~jheer/files/2007-AnimatedTrans-InfoVis.pdf) | Una transición breve ayuda a seguir un cambio, si los cuadros intermedios son datos válidos | Ninguna cifra intermedia |
| [Baudisch y otros, 2006](https://www.microsoft.com/en-us/research/?p=145436) | Mostrar el cambio en el acto y dejar un resplandor que lo explique | El brillo |
| [Cybulski y Medyńska-Gulij, 2018](https://www.mdpi.com/2220-9964/7/1/8), 60 estudiantes | En símbolos, tamaño y color juntos reducen los cambios que nadie ve. En departamentos pintados, la mejora no fue significativa | La onda cambia el grosor, el borde queda y la barra lo dice en palabras |
| [CHEX, 2016](https://cognitiveresearchjournal.springeropen.com/articles/10.1186/s41235-016-0033-4) | Un historial de cambios aparte no ayudó a quien hacía varias tareas | La marca va donde ya se mira |
| [Visualizaciones «jugosas», 2026](https://arxiv.org/pdf/2610.08681), 119 personas | Suben el interés; hacerlas más intensas no lo sube más. Recomiendan mesura en temas serios | Intensidad moderada y ajustable |
| [Infografías «jugosas» y sobrias, 2025](https://arxiv.org/pdf/2506.17011) | Resultados mixtos: una pregunta la acertaron 12 con la sobria y 7 con la otra | Apagados de siempre |
| [NUREG-0700](https://www.nrc.gov/docs/ML0217/ML021700337.pdf), 1.1-41 | Lo crítico se distingue, y se resalta con moderación | Solo el rojo nuevo queda hasta verlo |
| [Apple, actividades en vivo](https://developer.apple.com/design/human-interface-guidelines/live-activities.md) | Avisar solo de lo esencial, y llevar directo al detalle | El botón «Ver» |
| [Into the Breach](https://gamedeveloper.com/design/-i-into-the-breach-i-dev-on-ui-design-sacrifice-cool-ideas-for-the-sake-of-clarity-every-time-) | Sacrificar siempre la idea vistosa por la clara | La lista de abajo |

## Lo que se descartó

- **Números que ruedan, zoom o vuelos en el mapa.** Por las reglas 4 y 1 de esta página, y porque lo que viaja es lo que más distrae.
- **Rojos que parpadean sin parar.** Con varios en rojo, parpadea todo y no se nota el nuevo.
- **Festejos, puntos o rachas.** El Tablero cuenta emergencias y muertes.
- **Sonido.** Es una oficina, y el navegador lo bloquea hasta que alguien toca la página.
- **Apagar lo que no cambió.** Lo que sigue grave se vería menos.
- **Un aviso en el título de la pestaña.** El Tablero no consulta mientras la pestaña está oculta.

## Otras ideas para el menú, sin hacer

Quedan para que el propietario elija: el repaso desde la última visita de cada persona (pide guardar cifras en el navegador o en el
servidor, y hoy no se guarda ninguna), vigilar un departamento, y horas tranquilas para la sala.

## Cómo está hecho

`efectos.js` dice qué cambió, sin HTML. `efectos-vista.js` dibuja la barra, pone las marcas y mueve. `tablero-efectos.css` lleva las marcas quietas.
`app.js` llama a `sigue`, `barra` y `pinta` en cada dibujo. La decisión y lo que se paga están en la
[ronda](../rondas/2026-12-30-efectos-de-actualizacion.md).
