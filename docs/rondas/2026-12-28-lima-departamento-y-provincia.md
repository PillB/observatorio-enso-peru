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
| R6 | 73 574 titulares con su resumen, de unos 30 días repartidos por cada fuente archivada, con las reglas de antes y con las nuevas: cambian los lugares publicados de 250 y se leyeron todos. 124 no tenían lugar y ahora tienen, 100 de ellos de Villa El Salvador; ninguno queda sin lugar. 52 pierden uno de los que tenían: casi todos son la provincia de Lima en notas del Gobierno Regional de Lima, donde sobraba; una ruta «Huacho-Lima» y una lista «Huacho, Santa María, Lima» pierden una Lima correcta (T159). Dos quedan con un lugar de más que no es nuevo de estas reglas (una empresa de buses «Santa Catalina» y un colegio «San Martín»), y una lista de ríos con el Santa suma Áncash a La Libertad | `python -m tools.geo_eval` con cada una de las tres muestras |
| R7 | Una nota guardada se vuelve a ubicar en cada publicación, así que las viejas también se corrigen; `GEO_VERSION` pasa a 3 | `geo_overrides.relocate` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

**«Lima» es el departamento solo cuando el texto lo dice.** Alternativa: que «Lima» a secas sea el departamento, como Piura o Cusco. No
exagera la precisión, pero la mayoría de las notas dice «Lima» por la ciudad, y perderían la provincia.

1. «Lluvias en la sierra de Lima» caía en una provincia que está en la costa. Fixed: «sierra» y «serranía» piden el departamento, también con
   «norte», «sur» o «centro».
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

## Lo que hallaron las revisiones

DOM y DSV, ARC y QRE leyeron el commit 9e2e9c93 y aprobaron con cambios. Cada punto tiene su caso en
`test_the_department_of_lima_is_not_its_province_and_canta_is_a_place`.

11. ARC: «Mar caliente frente a Piura, Lima e Ica» terminaba en un `KeyError`. Fixed.
12. ARC y QRE: tras un distrito de la capital, «Lima» pasaba a ser el departamento y ya no respaldaba a los demás («Chorrillos, Lima: hay
    heridos de Miraflores»; «Surco, Lima»; «distrito de Miraflores, provincia y departamento de Lima»). Fixed: ahí es la provincia. La
    primera corrección de «provincia y departamento de» valía para todos los departamentos y le quitaba el distrito a Piura; lo mostró
    repetir la comparación. Vale solo para Lima.
13. ARC: 12 notas del Gobierno Regional de Lima seguían en la capital, porque «gobernador regional» no pedía el departamento o porque el
    resto de la nota decía «Lima». Fixed.
14. DOM: «Temblor en Lima: a 25 km al oeste de Mala, Cañete» dejaba de verse en Cañete. Fixed: queda la provincia de la referencia.
15. DOM: el mensaje que motivó este cambio perdía «los distritos ubicados al norte de Lima Metropolitana». Fixed: `WITHIN_RE`.
16. QRE: «A 35 km al este de Lima, Chosica amanece bajo el lodo» perdía Chosica. Fixed: la distancia pasa solo a lo que contiene al
    primer nombre, o a lo que se le une con «y».
17. DOM: una lista de ríos en mayúsculas daba el distrito de Lurín. Fixed.
18. ARC: ordenar todos los nombres comunes al final ubicaba «Luya Urco», un barrio de Chachapoyas, en la provincia de Luya. Fixed.
19. QRE: dos objeciones de arriba no tenían una prueba que pudiera fallar. Fixed: 30 cambios deliberados de estas reglas, todos notados.
20. DOM: las tres muestras etiquetadas casi no contienen estos casos, así que su 0 % dice poco de este cambio. Se etiquetan a ciegas 110
    notas más.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T159 | 2026-12-28 | «Lima» es la provincia salvo que el texto diga «región», «departamento», «provincias», «sierra» o «gobernador regional», o que acote otro lugar del departamento («Canta, Lima»). Un nombre común (Canta, Grau, Requena) cuenta si el texto nombra su departamento o si un vecino de su enumeración está en él | «Costa de Lima» queda en la provincia aunque hable de Cañete o Barranca. «Región Lima» usa el código del departamento, que también incluye a Lima Metropolitana: la región son otras nueve provincias y no tiene un código propio. En «Huacho-Lima» y en una lista como «Huacho, Santa María, Lima» no se marca la provincia de Lima. «En Canta» sin otro lugar del departamento sigue sin ubicarse. Los ríos de una enumeración dan como mucho su departamento, y el Santa suma Áncash a una nota de La Libertad | Una nota mal ubicada es peor que una sin lugar. En la comparación ninguna nota quedó sin lugar | Si una nota de Lima mal ubicada llega por la consola de lugares |
