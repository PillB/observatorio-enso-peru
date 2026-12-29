# 2026-12-28 · El recolector no toca la red de la casa, y ACTUALIZAR comprueba de dónde sale el kit

Encargo del propietario: revisar a dónde pide y cómo se actualiza el recolector del Perú. Puertas:
G0, G1, G1b, G2, G3a, G3b, G6, G7, G8 y G9.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El kit corre en la computadora de una persona y pide lo que dicen el registro y los enlaces de páginas ajenas. Se revisó a dónde puede pedir y cómo se actualiza | Lectura de `peru_collector.py` e `instalar.sh` |
| R1 | Metas: ningún pedido ni conexión llega a la red local; no se instala un kit que no sea el de un commit de `main`, al que le falte un programa o más viejo que el instalado | Escritas antes; con un cliente sin la protección, el servidor local recibe el pedido |
| R2 | No cambia ningún dato. Las reglas de direcciones salen de [IANA](https://www.iana.org/assignments/ipv6-address-space/ipv6-address-space.xhtml) (las que se reparten son 2000::/3) y de [RIPE-690](https://www.ripe.net/publications/docs/ripe-690/) (recomienda dar a una casa de un /56 a un /48, y cada red de adentro es un /64); el riesgo, de [NCC Group](https://www.nccgroup.com/research/state-of-dns-rebinding-in-2023/) | Leídas el 28 de diciembre. Ese día, de los 92 servidores del registro, 87 respondían a la consulta de su nombre y ninguno se rechazó; cuatro páginas dieron lo mismo con la protección y sin ella |
| R3 | Tres decisiones con sus alternativas, abajo | Las de cada una |
| R4 | Dieciséis dudas, abajo. Tres rondas de revisiones independientes hallaron faltas; las que cambiaban un resultado tienen prueba, y las otras están en T158 y T167 | Las de cada fila |
| R5 | `enso/red_publica.py`, `tools/kit_origin.py`, `instalar.sh` e `instalar.ps1` | Las mismas |
| R6 | El kit armado con este repositorio pasa; uno con un archivo cambiado, de más o de menos, otra versión, otra fecha o sin respuesta de GitHub no se instala | `test_kit_origin.py`, que corre `instalar.sh --actualizar` |
| R7 | Una instalación anterior no tiene la comprobación: la estrena después de su próximo ACTUALIZAR | Sin prueba: es del orden de los pasos |
| R8 | Informe en el PR. Sin verificar aquí: ACTUALIZAR en un Mac de verdad | `test_it_writes_what_it_checked_and_nothing_when_it_refuses`, `test_the_probe_of_the_registry_does_not_reach_the_local_network` y el trabajo `install (windows-latest)` |

**Camino de vuelta:** revertir el PR publica un kit sin `kit_origin.py`, que las instalaciones con la comprobación rechazan: en esos equipos
se descarga el .zip y se ejecuta `INSTALAR`, que conserva el token (`docs/servidor-peru.md`, Mantenimiento).

**Decisiones:**

- Consultar el nombre una vez y conectarse a la dirección que se miró. La primera versión miraba la dirección con la conexión ya abierta:
  no mandaba el pedido, pero llegaba a abrirla, y el error publicado distinguía un puerto abierto de uno cerrado. Una lista de servidores
  permitidos cambiaría con el registro, sin reinstalar.
- Comparar cada archivo con git, contra firmar el kit (habría que guardar una clave) o la atestación de GitHub (pide instalar `gh` en ese equipo).
- La edad del kit la da GitHub (la fecha de su commit), contra creerle la que trae escrita. La que trae tiene que ser la misma, porque queda
  en la instalación y con ella se mira el kit siguiente. Tampoco puede ser de un día que no ha llegado: la escribe el equipo de quien hizo el
  commit. Preguntar a GitHub si el commit instalado está en el historial del nuevo sería más exacto; pide otra respuesta en cada
  actualización, y no se hizo (T158).
- La comprobación instalada no conoce un programa agregado al kit después de ella y no diría que falta: lo ya comprobado corre después su
  propia comprobación. Contra eso, armar el kit en el equipo con `git`, sin .zip que comparar: baja mucho más y no trae el registro armado
  al publicar.

## Decision red team

1. ¿Y si el equipo sale por un proxy de su institución? Se sigue usando; el nombre lo resuelve el proxy, y la URL se mira antes. Fixed:
   `test_a_local_address_in_the_url_is_refused_also_through_a_proxy`. Lo que ahí no se ve es la T167.
2. ¿Y si una red usa IPv6 con traducción? Fixed: vale la IPv4 que lleva dentro (`test_what_counts_as_the_internet`).
3. ¿Y si el nombre contesta otra dirección al conectar? Fixed: no se consulta otra vez (`test_the_connection_goes_to_the_address_that_was_checked`).
4. ¿Y si el equipo de la casa tiene una dirección de internet, como en IPv6? Fixed:
   `test_a_public_address_of_this_computer_or_its_network_is_also_local`. La del router y la de un vecino en una IPv4 de internet no se
   reconocen. Trade-off T167.
5. ¿Y si la primera dirección de una fuente no contesta? Fixed: se prueba la siguiente (`test_the_next_address_is_tried_when_the_first_does_not_answer`).
6. ¿Y si httpx cambia por dentro? Fixed: la protección falla con un error, no deja de proteger en silencio, y su versión es exacta (T168).
7. ¿Y si el kit publicado no pasa su propia comprobación? Fixed: se corre también antes de publicarlo.
8. ¿Y si al kit le falta un programa? Todo lo demás es del repositorio y el recolector no arrancaría. Fixed:
   `test_a_kit_that_lacks_one_file_of_its_commit_stops_the_update`, y la lista se compara con la que arma el kit. Uno que la instalada no
   conoce lo exige la comprobación del kit nuevo (`test_update_installs_nothing_that_it_could_not_check`).
9. ¿Y si ofrecen un kit viejo, que también es del repositorio, o uno bueno con la fecha de 2099, que dejaría a ese equipo sin
   actualizaciones? Fixed: `test_an_older_kit_does_not_replace_a_newer_one` y `test_the_date_that_a_kit_says_is_the_one_github_gives`.
   Lo mismo si trae una dirección del sitio con una letra que no cabe en una cabecera: `test_the_address_of_the_site_that_a_kit_brings_can_go_in_a_header`.
10. ¿Y si ACTUALIZAR se corre desde otra carpeta? Fixed: se compara con la instalación, no con la carpeta del programa
    (`test_update_installs_nothing_that_it_could_not_check`).
11. ¿Y si la comprobación cambia y los equipos ya instalados rechazan el kit nuevo? Fixed: el flujo prueba el kit nuevo con el programa del
    publicado y avisa; si no lo pudo bajar, también lo dice (`test_the_published_kit_is_checked_and_its_program_never_runs`, `test_the_run_says_when_the_published_kit_would_not_accept_the_new_one`).
12. ¿Y quien puede escribir en `main`? Trade-off T158.
13. ¿Y si un programa del kit es el de git con otros finales de línea o una marca de más? No arranca, o corta la dirección del kit siguiente. Fixed:
    `test_only_the_line_endings_of_each_system_are_accepted`.
14. ¿Y si el error publicado dice que un nombre existe en la red de la casa? Diría, por ejemplo, de qué marca es el router. Fixed para los
    nombres que solo existen ahí, con el mismo error y sin lo que tardó (`test_the_answer_does_not_say_which_names_the_local_network_knows`),
    y para una redirección a uno de ellos, en la recolección y en la sonda del registro, que corre en el mismo equipo
    (`test_a_redirect_of_the_router_does_not_publish_where_it_went`). Los que también existen en internet: Trade-off T167.
15. ¿Y si alguien cambia el .zip publicado, cuyo programa corre en la CI? Fixed: corre el que git tiene en su commit, y solo si está en
    `main`. La primera versión usaba las reglas del commit nuevo: un cambio de reglas parecía un kit adulterado y detenía la publicación
    (`test_the_published_kit_is_checked_and_its_program_never_runs`). El bueno se publica encima; queda una copia del otro y la corrida
    termina en rojo (`test_someone_hears_of_a_published_kit_that_did_not_pass`).
16. ¿Y si otro programa del equipo mira los argumentos de `curl` y ve el token? Fixed: va por la entrada
    (`test_the_token_is_not_in_the_list_of_processes`).
17. ¿Y si la red le da a `api.github.com` una dirección interna? El recolector publicaba igual y VERIFICAR decía «no hay conexión con GitHub»:
    pasó en una máquina de la CI el 29 de diciembre. Fixed: esa revisión pide una dirección fija y su certificado prueba quién contesta, así
    que no mira la red (`test_the_check_reaches_github_where_the_network_gives_it_a_private_address`). Las fuentes siguen protegidas.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T158 | 2026-12-28 | ACTUALIZAR compara cada programa del kit con el de un commit de `main`; el kit no lleva una firma aparte | Quien pueda escribir en `main` puede publicar un kit que pasa. En GitHub, cambiar un archivo publicado pide el mismo permiso que escribir en el repositorio («Contents»): la comprobación separa las dos cosas solo si una regla protege `main`; sin ella deja un rastro, porque el programa tiene que estar en el historial. La edad se mira por la fecha del commit y no por su parentesco: pasa uno de una rama ya fusionada, más nuevo que el instalado, al que le falte un arreglo que el instalado ya tiene. `registry/sources.json` y el resto de `kit.json` se arman al publicar: tienen que estar, y solo se miran la versión, la fecha y que la dirección del sitio sirva. La comprobación instalada decide sobre los kits que vienen: rechaza todo cambio de composición que no conoce (otro archivo armado al publicar, uno que deja de ir en el kit y sigue en el repositorio, otra forma u otra carpeta) y una vuelta atrás; en esos casos se instala con el .zip, y la corrida avisa antes de publicar. Un equipo con el reloj atrasado más de un día rechaza un kit de hoy; el mensaje lo dice. Un kit publicado que no pasa no detiene la corrida: el bueno lo reemplaza, queda una copia 90 días y la corrida de `main` termina en rojo, también si solo falló una respuesta de GitHub. Uno al que le falte la comprobación da solo un aviso hasta que `main` la tenga; después, si la corrida anterior no llegó a publicar, esa alarma puede ser falsa una vez | Una firma obliga a guardar una clave en otro lugar. Preguntar también por el parentesco pide otra respuesta de GitHub en cada actualización, y los kits salen solo de `main`, uno tras otro | Al proteger `main`, y si el registro llega a decir algo más que direcciones |
| T167 | 2026-12-28 | El recolector no pide nada a las direcciones privadas de la red donde corre, a la del propio equipo ni, en IPv6, a las de su casa (los primeros 48 bits) | Una fuente en esa misma red no se podría leer. No reconoce la dirección de internet del router, que algunos contestan desde adentro ([NCC Group, 2023](https://www.nccgroup.com/research/state-of-dns-rebinding-in-2023/)); en una red con IPv4 de internet, a los equipos vecinos; un traductor de IPv6 a IPv4 con un prefijo propio del proveedor; ni, si el equipo sale por un proxy, un nombre que apunte a la red del proxy. Si el router contesta en lugar de un sitio que existe en internet (`routerlogin.net`, o una página bloqueada), lo publicado dice que ahí falló, y en otra casa diría que respondió. Una redirección a un nombre que no dio una dirección se publica sin decir a cuál, aunque sea un sitio de internet que ya no existe, y ninguna se publica con lo que va tras el «?»: el destino completo queda solo en el registro del equipo. De lo que se mide desde el Perú, el registro de fuentes pierde ese destino o lo que sigue al «?»: n8n deja de leer el robots.txt de ese servidor, o mira otra ruta. Lo que miden los equipos de GitHub va entero; el 28 de diciembre ninguna de las 888 mediciones guardadas tenía una redirección así. No pasan por esta protección los pedidos a la API de GitHub ni `git`, que van siempre al mismo servidor; y en Windows el sistema puede pedir por su cuenta una dirección escrita en el certificado de un servidor | Ninguna fuente del registro está en la red de una casa; dejar de usar el proxy dejaría sin recolector a quien lo necesita. Saber la dirección del router obligaría a preguntársela a un servicio ajeno en cada corrida, y permitir solo servidores de una lista dejaría de leer los documentos que las fuentes publican en otros | Si el recolector pasa a un equipo de una institución que también publica una fuente |
