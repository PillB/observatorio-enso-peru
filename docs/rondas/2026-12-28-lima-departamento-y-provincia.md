# 2026-12-28 · «Canta, sierra de Lima» se ubicaba en la provincia de Lima

Encargo del propietario: ordenar por prioridad las fallas que encontraron las revisiones y arreglarlas. Puertas: G1, G1b, G2,
G3b, G4 y G6. Roles: DOM y DSV (en una sesión), ARC y QRE. ADV (`severity.py`) y SEC (la lista de complejidad, que solo baja) no lo
revisaron en sesiones aparte.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | «Lima» era siempre la provincia, Lima Metropolitana. «Región Lima» y «Lima provincias» no daban ningún lugar, «departamento de Lima» daba la provincia, y Canta no contaba porque su departamento se nombra después | Mensajes del canal del SENAMHI del 9 y del 27 de noviembre; 11 de las 17 primeras pruebas fallaban |
| R1 | Meta: ninguna nota pierde un lugar correcto, y las tres muestras etiquetadas a mano no bajan | `test_the_department_of_lima_is_not_its_province_and_canta_is_a_place`, escrita antes |
| R2 | `docs/georreferenciacion.md` ya decía que el nivel explícito decide y que «(Lima)» es el departamento; el código solo lo cumplía entre paréntesis | Lectura de `geo.py` |
| R3 | Tres decisiones, abajo | Abajo |
| R4 | Las objeciones, abajo | Abajo |
| R5 | En `geo.py`: «Lima» tiene los dos códigos y `_resolve` elige; `_in_order`, `_bounds` y `_beside`; `RIVERS_RE` y `_landmarks`; `_distance` y `_referred_provinces`. En `severity.py`, «aviso de nivel rojo» | `test_geo.py`, `test_avisos_directos.py` |
| R6 | 73 574 titulares con su resumen, de unos 30 días repartidos por cada fuente archivada, con las reglas de antes y con las nuevas: cambian los lugares de 252 y se leyeron todos. 124 no tenían lugar y ahora tienen, 100 de ellos de Villa El Salvador; ninguno queda sin lugar. Dos quedan con un lugar de más que no es nuevo de estas reglas (una empresa de buses «Santa Catalina» y un colegio «San Martín»). Las tres muestras etiquetadas siguen con 0 % mal ubicadas | `python -m tools.geo_eval` |
| R7 | Una nota guardada se vuelve a ubicar en cada publicación, así que las viejas también se corrigen; `GEO_VERSION` pasa a 3 | `geo_overrides.relocate` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

**«Lima» es el departamento solo cuando el texto lo dice.** Alternativa: que «Lima» a secas sea el departamento, como Piura o Cusco. No
exagera la precisión, pero la mayoría de las notas dice «Lima» por la ciudad, y perderían la provincia.

1. «Lluvias en la sierra de Lima» caía en una provincia que está en la costa. Fixed: «sierra» y «serranía» piden el departamento.
2. «Costa de Lima» puede ser cualquiera de las dos. Accepted: queda la provincia, como antes.
3. En «ruta Huacho-Lima» o «Huacho, Lima» el segundo nombre acota al primero. En la ruta se pierde el destino. Accepted: el lugar de
   la nota es el primero, y la regla ya era esa para los otros 24 departamentos. Trade-off T159.

**Un nombre que también es una palabra cuenta con el apoyo de sus vecinos.** Alternativa: sacar «Canta» de la lista de nombres comunes.
Es más simple; a cambio «Canta y baila» o la avenida Canta Callao entrarían al mapa.

4. Un vecino de otro departamento no apoya nada. Fixed: tiene que ser del mismo: «“Canta y Baila” en Cusco» no da Canta.
5. Dos nombres comunes se apoyarían entre sí. Fixed: `_beside` solo mira los que no lo son.

**Los ríos de una enumeración no son distritos.** Lo mostró la comparación: al saberse el departamento, «los ríos Chillón, Rímac y Lurín»
se volvían los distritos de Rímac y Lurín. Alternativa: agregar Chillón al nomenclátor. Arregla ese caso y no los de Alamor o Aguaytía.

6. Una crecida de «los ríos Chira, Piura y Tumbes» se quedaba sin lugar. Fixed: cada río de `LANDMARKS` da su departamento.
7. «Quebradas Pedregal, Quirio y Chosica» descarta Chosica. Accepted: ya pasaba cuando el primer nombre era conocido.

**Lo demás que mostró la comparación.** 8. «El Salvador» en «Villa El Salvador» se leía como el país, y la nota entera quedaba sin lugar:
«Lluvias inundan avenida en Villa El Salvador» no salía en el mapa. Fixed. 9. En «72 km al O de Chimbote, Santa – Áncash», la distancia
valía para Chimbote y no para Santa. Fixed: vale para toda la enumeración. 10. «El SENAMHI mantiene un aviso de nivel rojo para Tumbes»
(canal, 4 de diciembre) quedaba sin nivel. Fixed: `test_a_message_that_changes_the_color_counts_the_new_one`.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T159 | 2026-12-28 | «Lima» es la provincia salvo que el texto diga «región», «departamento», «provincias» o «sierra», o que acote otro lugar del departamento («Canta, Lima»). Un nombre común (Canta, Grau, Requena) cuenta si el texto nombra su departamento o si un vecino de su enumeración está en él | «Costa de Lima» queda en la provincia aunque hable de Cañete o Barranca. En «Huacho-Lima» y en una lista como «Huacho, Santa María, Lima» no se marca la provincia de Lima. «En Canta» sin otro lugar del departamento sigue sin ubicarse. Los ríos de una enumeración dan como mucho su departamento | Una nota mal ubicada es peor que una sin lugar. En la comparación ninguna nota quedó sin lugar | Si una nota de Lima mal ubicada llega por la consola de lugares |
